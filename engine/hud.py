"""Japanese Gothic Console Arcade HUD, Title Menu, Pause & Victory Overlays
(Soulcalibur III / Castlevania PS2 / BlazBlue aesthetic).

Proportionally scaled from 720p so every portrait, beveled blade-bar, clock numeral,
and gothic filigree detail remains razor-sharp at 480p (PS2-era) and 720p alike!
"""
import math
import os
import pygame

from engine.config import (
    ARENA_NAME, FIGHTER_NAME, FIGHTER_TITLE, PALETTES, ROUNDS_TO_WIN, UI_DIR, VERSION,
)
from engine.math3d import clamp
from engine.roster import CHARACTER_IDS, ROSTER, character
from engine.stages import get_stage_spec

GOLD_LIGHT = (232, 202, 142)
GOLD_MID = (182, 148, 92)
GOLD_DARK = (108, 84, 52)
CRIMSON_DEEP = (158, 24, 44)
CRIMSON_BRIGHT = (228, 44, 68)
OBSIDIAN = (14, 10, 22)


class GothicHUD:
    """Draws ornate 2D Japanese gothic arcade HUD and minimal 2-option Title Menu onto any PyGame surface."""

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.scale = height / 720.0
        self.fonts = {}
        self.portraits = {}       # (palette_idx, is_right) -> scaled Surface
        self._base_portrait = None
        self._load_base_portrait()
        self._rebuild_fonts()

    def resize(self, width, height):
        self.width = width
        self.height = height
        self.scale = height / 720.0
        self._rebuild_fonts()
        self._rebuild_portraits()

    def _s(self, px):
        return max(1, int(round(px * self.scale)))

    def _load_base_portrait(self):
        self._base_portraits = {}
        self._thumb_portraits = {}
        for cid in CHARACTER_IDS:
            p = os.path.join(UI_DIR, f"portrait_{cid}.png")
            try:
                raw = pygame.image.load(p)
                rgb = pygame.Surface(raw.get_size(), 0, 24)
                rgb.blit(raw, (0, 0))
                self._base_portraits[cid] = rgb
            except Exception:
                pass
        self._base_portrait = self._base_portraits.get("mireille")
        self._rebuild_portraits()

    @staticmethod
    def _grade_portrait_livery(base_surf, pal_idx):
        """Continuous smooth photographic LUT color-grading for mirror liveries (zero threshold seams!)."""
        if pal_idx == 0:
            return base_surf.copy()
        surf = base_surf.copy()
        w, h = surf.get_size()
        surf.lock()
        for y in range(h):
            for x in range(w):
                r, g, b, *_ = surf.get_at((x, y))
                rf, gf, bf = r / 255.0, g / 255.0, b / 255.0
                lum = 0.299 * rf + 0.587 * gf + 0.114 * bf
                # Continuous shadow/hair weight (high in dark hair/bg, smoothly 0 in bright porcelain skin!)
                w_dark = clamp((0.68 - lum) / 0.45, 0.0, 1.0) ** 1.4
                # Continuous crimson saturation weight (ribbon & red sleeve stripes!)
                w_red = clamp((rf - max(gf, bf) - 0.06) / 0.28, 0.0, 1.0)

                if pal_idx == 1:
                    # ALABASTER SAINT: moonlit silver-platinum hair + glacial sapphire accents, luminous porcelain skin
                    nr = rf * (1.0 - w_dark * 0.35) + (lum * 0.72 + 0.22) * w_dark * 0.58
                    ng = gf * (1.0 - w_dark * 0.32) + (lum * 0.76 + 0.25) * w_dark * 0.60
                    nb = bf * (1.0 - w_dark * 0.22) + (lum * 0.86 + 0.32) * w_dark * 0.64
                    # Smoothly shift crimson ribbon -> sapphire blue
                    nr = nr * (1.0 - w_red * 0.65) + 0.22 * lum * w_red * 0.65
                    ng = ng * (1.0 - w_red * 0.25) + 0.62 * lum * w_red * 0.45
                    nb = min(1.0, nb + w_red * 0.48)
                elif pal_idx == 2:
                    # VELVET MOURNER: cool regal amethyst shadows & plum glow, pale porcelain skin preserved
                    nr = rf * (1.0 + 0.14 * w_dark) + 0.05 * w_dark
                    ng = gf * (1.0 - 0.14 * w_dark)
                    nb = bf * (1.0 + 0.22 * w_dark) + 0.09 * w_dark
                    # Shift crimson ribbon smoothly toward royal violet
                    nb = min(1.0, nb + w_red * 0.44)
                    nr = nr * (1.0 - w_red * 0.12)
                else:
                    # GILDED RELIC: candlelit antique gold ribbon & warm sepia-bronze shadows, ivory skin
                    nr = rf * (1.0 + 0.12 * w_dark) + 0.03 * w_dark
                    ng = gf * (1.0 + 0.04 * w_dark) + 0.01 * w_dark
                    nb = bf * (1.0 - 0.26 * w_dark)
                    # Shift crimson ribbon smoothly toward burnished antique gold
                    ng = min(1.0, ng + w_red * 0.38)
                    nr = min(1.0, nr + w_red * 0.16)
                    nb = nb * (1.0 - w_red * 0.45)

                surf.set_at((x, y), (
                    clamp(int(nr * 255.0), 0, 255),
                    clamp(int(ng * 255.0), 0, 255),
                    clamp(int(nb * 255.0), 0, 255),
                ))
        surf.unlock()
        return surf

    def _rebuild_portraits(self):
        self.portraits.clear()
        self._thumb_portraits.clear()
        sz = self._s(74)
        tsz = self._s(52)
        for cid, base_im in self._base_portraits.items():
            scaled = pygame.transform.smoothscale(base_im, (sz, sz))
            self._thumb_portraits[cid] = pygame.transform.smoothscale(base_im, (tsz, tsz))
            for idx in range(len(PALETTES)):
                left_p = self._grade_portrait_livery(scaled, idx) if cid == "mireille" else scaled.copy()
                right_p = pygame.transform.flip(left_p, True, False)
                self.portraits[(cid, idx, False)] = left_p
                self.portraits[(cid, idx, True)] = right_p
                if cid == "mireille":
                    self.portraits[(idx, False)] = left_p
                    self.portraits[(idx, True)] = right_p

    def _rebuild_fonts(self):
        serif_candidates = ["georgia", "garamond", "timesnewroman", "dejavuserif", "liberationserif"]
        sans_candidates = ["trebuchetms", "segoeui", "impact", "arial", "dejavusans"]

        def pick(cands, size, bold=True):
            px = max(11, int(round(size * self.scale)))
            for name in cands:
                matched = pygame.font.match_font(name, bold=bold)
                if matched:
                    return pygame.font.Font(matched, px)
            return pygame.font.Font(None, px)

        self.fonts["title_big"] = pick(serif_candidates, 56, True)
        self.fonts["title_sub"] = pick(serif_candidates, 18, True)
        self.fonts["menu"] = pick(serif_candidates, 29, True)
        self.fonts["menu_small"] = pick(sans_candidates, 17, True)
        self.fonts["hud_name"] = pick(serif_candidates, 22, True)
        self.fonts["hud_small"] = pick(sans_candidates, 14, True)
        self.fonts["timer"] = pick(serif_candidates, 40, True)
        self.fonts["banner_big"] = pick(serif_candidates, 62, True)
        self.fonts["banner_sub"] = pick(serif_candidates, 22, True)
        self.fonts["combo_num"] = pick(serif_candidates, 48, True)
        self.fonts["combo_lbl"] = pick(sans_candidates, 17, True)
        self.fonts["footer"] = pick(sans_candidates, 14, False)

    def _draw_outlined_text(self, surf, font, text, pos, color, outline=(10, 5, 14), align="topleft", thickness=2):
        th = max(1, int(round(thickness * self.scale)))
        base = font.render(text, True, color)
        out = font.render(text, True, outline)
        rect = base.get_rect()
        setattr(rect, align, pos)
        for ox, oy in ((-th, 0), (th, 0), (0, -th), (0, th), (-th, -th), (th, -th), (-th, th), (th, th)):
            surf.blit(out, (rect.x + ox, rect.y + oy))
        surf.blit(base, rect)
        return rect

    def _draw_diamond(self, surf, cx, cy, r, fill, border=None, bw=1):
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        pygame.draw.polygon(surf, fill, pts)
        if border is not None:
            pygame.draw.polygon(surf, border, pts, max(1, bw))

    # --------------------------------------------------------------------------
    # TITLE / MAIN MENU (STRICTLY TWO OPTIONS: PLAYER VS CPU & CPU VS CPU)
    # --------------------------------------------------------------------------
    def draw_title_menu(self, surf, selected_idx, p1_pal_idx, p2_pal_idx, time_now, mode_tag, p1_char="mireille", p2_char="isolde", stage_id="saint_veronikas_belfry"):
        st_spec = get_stage_spec(stage_id)
        W, H = self.width, self.height

        # Atmospheric dark nocturnal vignette scrim on left for ultra-clean typography
        panel_w = int(W * 0.48)
        scrim = pygame.Surface((panel_w, H), pygame.SRCALPHA)
        for x in range(0, panel_w, 4):
            a = int(212 * max(0.0, 1.0 - (x / float(panel_w)) ** 1.45))
            pygame.draw.rect(scrim, (9, 6, 16, a), (x, 0, 4, H))
        surf.blit(scrim, (0, 0))

        # Ornate gothic gilded vertical filigree blade line on left margin
        mx = self._s(54)
        lx = mx - self._s(20)
        pygame.draw.line(surf, GOLD_DARK, (lx, self._s(78)), (lx, H - self._s(82)), max(1, self._s(2)))
        pygame.draw.line(surf, CRIMSON_DEEP, (lx + self._s(3), self._s(96)), (lx + self._s(3), H - self._s(98)), 1)
        self._draw_diamond(surf, lx, self._s(78), self._s(6), CRIMSON_BRIGHT, GOLD_LIGHT, 1)
        self._draw_diamond(surf, lx, H - self._s(82), self._s(5), GOLD_MID, GOLD_LIGHT, 1)

        # Title Crest Typography
        self._draw_outlined_text(
            surf, self.fonts["title_big"], "QUEEN'S",
            (mx, self._s(82)), (250, 240, 236), outline=(18, 6, 14), thickness=3
        )
        self._draw_outlined_text(
            surf, self.fonts["title_big"], "BATTLEGROUND",
            (mx, self._s(138)), (226, 42, 66), outline=(14, 4, 10), thickness=3
        )

        # Ornate gothic filigree divider with center crimson diamond
        div_y = self._s(206)
        div_w = self._s(430)
        pygame.draw.line(surf, GOLD_MID, (mx, div_y), (mx + div_w, div_y), max(1, self._s(2)))
        pygame.draw.line(surf, CRIMSON_DEEP, (mx, div_y + self._s(3)), (mx + div_w - self._s(40), div_y + self._s(3)), 1)
        self._draw_diamond(surf, mx + div_w, div_y, self._s(4), GOLD_LIGHT, CRIMSON_DEEP, 1)

        self._draw_outlined_text(
            surf, self.fonts["title_sub"],
            f"{st_spec['name']}  |  v{VERSION}",
            (mx, div_y + self._s(11)), GOLD_LIGHT, thickness=1
        )
        p1_spec = character(p1_char)
        p2_spec = character(p2_char)
        self._draw_outlined_text(
            surf, self.fonts["hud_small"],
            f"1P: {p1_spec['name']}  —  {p1_spec['title']}   ({p1_spec['style'].upper()} | {p1_spec['weapon'].upper()})",
            (mx, div_y + self._s(34)), p1_spec["color"], thickness=1
        )

        # STRICTLY TWO MAIN MENU OPTIONS (per specification)
        options = [
            ("PLAYER VS CPU", "FACE THE BELFRY AI IN SINGLE COMBAT"),
            ("CPU VS CPU", "SPECTATE AN AUTONOMOUS DUEL"),
        ]
        pulse = 0.5 + 0.5 * math.sin(time_now * 5.2)
        y_base = self._s(264)
        step_y = self._s(78)

        for idx, (label, desc) in enumerate(options):
            is_sel = (idx == selected_idx)
            by = y_base + idx * step_y
            bw = self._s(410)
            bh = self._s(64)
            box = pygame.Surface((bw, bh), pygame.SRCALPHA)
            pts = [(0, 0), (bw - self._s(20), 0), (bw, bh // 2), (bw - self._s(20), bh), (0, bh)]
            if is_sel:
                bg_a = int(180 + 32 * pulse)
                pygame.draw.polygon(box, (92, 14, 30, bg_a), pts)
                # Antique gold outer filigree + crimson inner sheen
                pygame.draw.polygon(box, (*GOLD_LIGHT, 235), pts, max(2, self._s(2)))
                inner_pts = [(self._s(4), self._s(4)), (bw - self._s(22), self._s(4)), (bw - self._s(5), bh // 2), (bw - self._s(22), bh - self._s(4)), (self._s(4), bh - self._s(4))]
                pygame.draw.polygon(box, (*CRIMSON_BRIGHT, 165), inner_pts, 1)
                pygame.draw.rect(box, (*GOLD_LIGHT, 235), (0, 0, self._s(6), bh))
            else:
                pygame.draw.polygon(box, (18, 14, 28, 155), pts)
                pygame.draw.polygon(box, (*GOLD_DARK, 175), pts, 1)
            surf.blit(box, (mx, by))

            txt_col = (255, 246, 240) if is_sel else (178, 168, 188)
            sub_col = GOLD_LIGHT if is_sel else (126, 116, 138)
            if is_sel:
                self._draw_diamond(surf, mx + self._s(22), by + self._s(24), self._s(6), GOLD_LIGHT, CRIMSON_BRIGHT, 1)
            self._draw_outlined_text(
                surf, self.fonts["menu"], label,
                (mx + self._s(42), by + self._s(9)), txt_col, thickness=2
            )
            self._draw_outlined_text(
                surf, self.fonts["hud_small"], desc,
                (mx + self._s(44), by + self._s(44)), sub_col, thickness=1
            )

        # 7-Fighter Gothic Arcade Roster Selector (live 3D showcase preview!)
        ros_y = self._s(430)
        p1_pal = PALETTES[p1_pal_idx]
        p2_pal = PALETTES[p2_pal_idx]
        pb_w, pb_h = self._s(472), self._s(176)
        pbar = pygame.Surface((pb_w, pb_h), pygame.SRCALPHA)
        pygame.draw.rect(pbar, (14, 10, 24, 196), (0, 0, pb_w, pb_h))
        pygame.draw.rect(pbar, (*GOLD_MID, 215), (0, 0, pb_w, pb_h), 1)
        pygame.draw.rect(pbar, (*CRIMSON_DEEP, 140), (self._s(3), self._s(3), pb_w - self._s(6), pb_h - self._s(6)), 1)
        surf.blit(pbar, (mx, ros_y))

        self._draw_outlined_text(
            surf, self.fonts["hud_small"], f"ROSTER & STAGE   [L/R: 1P]  [Q/E: 2P]  [V/B: {st_spec['short']}]",
            (mx + self._s(12), ros_y + self._s(8)), GOLD_LIGHT, thickness=1
        )

        # 7-portrait horizontal icon strip
        tsz = self._s(52)
        gap = self._s(11)
        strip_x = mx + self._s(14)
        strip_y = ros_y + self._s(32)
        for i, cid in enumerate(CHARACTER_IDS):
            cx = strip_x + i * (tsz + gap)
            rect = pygame.Rect(cx, strip_y, tsz, tsz)
            pygame.draw.rect(surf, OBSIDIAN, rect.inflate(self._s(2), self._s(2)))
            th = self._thumb_portraits.get(cid)
            if th is not None:
                surf.blit(th, rect.topleft)
            is_p1 = (cid == p1_char)
            is_p2 = (cid == p2_char)
            if is_p1:
                pygame.draw.rect(surf, GOLD_LIGHT, rect.inflate(self._s(4), self._s(4)), max(2, self._s(2)))
                self._draw_outlined_text(surf, self.fonts["footer"], "1P", (cx + self._s(3), strip_y - self._s(1)), GOLD_LIGHT, thickness=1)
            if is_p2:
                pygame.draw.rect(surf, p2_spec["color"], rect, max(2, self._s(2)))
                self._draw_outlined_text(surf, self.fonts["footer"], "2P", (cx + tsz - self._s(3), strip_y + tsz - self._s(16)), p2_spec["color"], align="topright", thickness=1)
            if not is_p1 and not is_p2:
                pygame.draw.rect(surf, GOLD_DARK, rect, 1)

        # Selected 1P vs 2P Matchup Summary & Live Stat Bars
        info_y = strip_y + tsz + self._s(12)
        self._draw_outlined_text(
            surf, self.fonts["hud_small"],
            f"1P: {p1_spec['name']}  ({p1_pal['short']})   VS   2P: {p2_spec['name']}  ({p2_spec['style'].upper()})",
            (mx + self._s(14), info_y), (250, 242, 240), thickness=1
        )
        # Compact SPD / PWR / RCH bars for 1P fighter
        stat_y = info_y + self._s(26)
        for si, (lbl, val, col) in enumerate((
            ("SPD", p1_spec["speed"] / 1.25, (118, 224, 186)),
            ("PWR", p1_spec["damage"] / 1.25, (246, 132, 74)),
            ("RCH", p1_spec["reach"] / 1.25, (132, 196, 250)),
        )):
            sx = mx + self._s(14) + si * self._s(150)
            self._draw_outlined_text(surf, self.fonts["footer"], lbl, (sx, stat_y), GOLD_LIGHT, thickness=1)
            bx = sx + self._s(38)
            bw_s, bh_s = self._s(96), self._s(9)
            pygame.draw.rect(surf, (24, 18, 36), (bx, stat_y + self._s(4), bw_s, bh_s))
            pygame.draw.rect(surf, col, (bx, stat_y + self._s(4), int(bw_s * clamp(val, 0.1, 1.0)), bh_s))
            pygame.draw.rect(surf, GOLD_DARK, (bx, stat_y + self._s(4), bw_s, bh_s), 1)

        # Clean bottom utility footer bar
        foot_h = self._s(34)
        fbar = pygame.Surface((W, foot_h), pygame.SRCALPHA)
        fbar.fill((10, 7, 18, 215))
        pygame.draw.line(fbar, (*GOLD_MID, 185), (0, 0), (W, 0), 1)
        surf.blit(fbar, (0, H - foot_h))

        controls_txt = "UP/DOWN: Mode   ENTER/J: Fight   L/R: 1P   Q/E: 2P   V/B: Stage   C: Livery   F2: 480p/720p   F3: GL/SW   M: Mute"
        self._draw_outlined_text(
            surf, self.fonts["footer"], controls_txt,
            (self._s(20), H - self._s(24)), (214, 204, 222), thickness=1
        )
        self._draw_outlined_text(
            surf, self.fonts["footer"], mode_tag,
            (W - self._s(20), H - self._s(24)), GOLD_LIGHT, align="topright", thickness=1
        )

    # --------------------------------------------------------------------------
    # BATTLE HUD (PROPORTIONAL 720p / 480p JAPANESE GOTHIC CONSOLE LAYOUT)
    # --------------------------------------------------------------------------
    def draw_battle_hud(self, surf, combat, mode_tag, fps):
        W, H = self.width, self.height
        self._draw_fighter_top_bar(surf, combat.p1, is_left=True)
        self._draw_fighter_top_bar(surf, combat.p2, is_left=False)
        self._draw_center_timer(surf, combat)
        self._draw_stigmata_bar(surf, combat.p1, is_left=True, time_now=combat.time_now)
        self._draw_stigmata_bar(surf, combat.p2, is_left=False, time_now=combat.time_now)
        self._draw_side_callouts(surf, combat.p1, is_left=True)
        self._draw_side_callouts(surf, combat.p2, is_left=False)

        self._draw_witch_time(surf, combat)

        if combat.announcer_timer > 0.0 and combat.announcer_text:
            self._draw_announcer_banner(surf, combat.announcer_text, combat.announcer_sub, combat.phase)

        if combat.phase == "MATCH_END":
            self._draw_outlined_text(
                surf, self.fonts["menu_small"],
                "ENTER / J: REMATCH    |    ESC: RETURN TO TITLE",
                (W // 2, int(H * 0.62)), GOLD_LIGHT, align="center", thickness=2
            )

        # Unobtrusive bottom controls & telemetry
        hint = "WASD:8-Way  J:Chain/Side-Reap  K:Heavy  L:GuardBreak  U:Special  I:Guard/Parry  O:Last Rites  Shift:Dash (perfect dodge = Witch Time)"
        if combat.cpu_vs_cpu:
            hint = f"CPU VS CPU SPECTATOR  |  {ARENA_NAME}  |  F2: 480p/720p  |  F3: GL/SW  |  M: Mute  |  ESC: Title"
        self._draw_outlined_text(
            surf, self.fonts["footer"], hint,
            (W // 2, H - self._s(15)), (192, 182, 202), align="center", thickness=1
        )
        self._draw_outlined_text(
            surf, self.fonts["footer"], f"{mode_tag} {int(fps)}FPS",
            (W - self._s(14), self._s(5)), GOLD_MID, align="topright", thickness=1
        )

    def _draw_fighter_top_bar(self, surf, f, is_left):
        W = self.width
        pal = f.palette
        trim = pal.get("hud_trim", GOLD_LIGHT)
        top_y = self._s(20)
        port_sz = self._s(74)
        bar_w = self._s(452)
        bar_h = self._s(25)
        guard_h = self._s(7)
        slant = self._s(16)

        if is_left:
            px = self._s(18)
            bx = px + port_sz + self._s(10)
        else:
            px = W - self._s(18) - port_sz
            bx = px - self._s(10) - bar_w

        # Ornate Gothic Portrait Medallion with metallic filigree frame & corner diamond studs!
        pframe = pygame.Rect(px, top_y, port_sz, port_sz)
        pygame.draw.rect(surf, OBSIDIAN, pframe.inflate(self._s(4), self._s(4)))
        cid = getattr(f, "character_id", "mireille")
        port = self.portraits.get((cid, f.palette_idx, not is_left)) or self.portraits.get((f.palette_idx, not is_left))
        if port is not None:
            surf.blit(port, pframe.topleft)
        pygame.draw.rect(surf, trim, pframe, max(2, self._s(2)))
        pygame.draw.rect(surf, pal["hud_primary"], pframe.inflate(-self._s(4), -self._s(4)), max(1, self._s(2)))
        # Corner antique-gold studs
        st_r = self._s(3)
        for cx_s, cy_s in (pframe.topleft, pframe.topright, pframe.bottomleft, pframe.bottomright):
            self._draw_diamond(surf, cx_s, cy_s, st_r, GOLD_LIGHT, OBSIDIAN, 1)

        # Fighter Name + Livery Tag + 1P/CPU badge
        role = "CPU" if f.is_cpu else "1P"
        if getattr(f, "chill_frames", 0) > 0:
            role = f"{role}  *CHILLED*"
        sub_tag = pal['short'] if cid == 'mireille' else getattr(f, 'weapon_name', pal['short']).upper()
        label = f"{f.name}  [{sub_tag}]" if is_left else f"[{sub_tag}]  {f.name}"
        if is_left:
            self._draw_outlined_text(surf, self.fonts["hud_name"], label, (bx, top_y - self._s(2)), (250, 242, 240), thickness=2)
            self._draw_outlined_text(surf, self.fonts["hud_small"], role, (bx + bar_w, top_y + self._s(4)), trim, align="topright", thickness=1)
        else:
            self._draw_outlined_text(surf, self.fonts["hud_name"], label, (bx + bar_w, top_y - self._s(2)), (250, 242, 240), align="topright", thickness=2)
            self._draw_outlined_text(surf, self.fonts["hud_small"], role, (bx, top_y + self._s(4)), trim, thickness=1)

        # Beveled Cathedral-Blade HP Gauge (drains cleanly toward center belfry clock!)
        hy = top_y + self._s(27)
        hp_ratio = clamp(f.hp / f.MAX_HP, 0.0, 1.0)
        tr_ratio = clamp(f.hp_trail / f.MAX_HP, 0.0, 1.0)

        def blade_poly(x0, w_cur, y0, h_cur, anchor_left):
            if w_cur <= 2:
                return None
            if not anchor_left:
                rx = x0 + bar_w
                lx = rx - w_cur
                return [(lx + slant, y0), (rx, y0), (rx - slant, y0 + h_cur), (lx, y0 + h_cur)]
            else:
                lx = x0
                rx = lx + w_cur
                return [(lx, y0), (rx - slant, y0), (rx, y0 + h_cur), (lx + slant, y0 + h_cur)]

        bg_poly = blade_poly(bx, bar_w, hy, bar_h, not is_left)
        pygame.draw.polygon(surf, (16, 11, 24), bg_poly)

        # Amber-gold trailing damage bar
        tw = int(bar_w * tr_ratio)
        if tw > 2:
            t_poly = blade_poly(bx, tw, hy + 2, bar_h - 4, not is_left)
            if t_poly:
                pygame.draw.polygon(surf, (230, 162, 48), t_poly)

        # Active glossy HP blade fill
        hw = int(bar_w * hp_ratio)
        if hw > 2:
            h_poly = blade_poly(bx, hw, hy + 2, bar_h - 4, not is_left)
            fill_col = (232, 30, 54) if hp_ratio < 0.25 else pal["hud_primary"]
            hi_col = (255, 164, 174) if hp_ratio < 0.25 else pal["hud_secondary"]
            if h_poly:
                pygame.draw.polygon(surf, fill_col, h_poly)
                top_strip = blade_poly(bx, hw, hy + 2, max(2, (bar_h - 4) // 3), not is_left)
                if top_strip:
                    pygame.draw.polygon(surf, hi_col, top_strip)

        # Tarnished gold gothic bezel around HP bar
        pygame.draw.polygon(surf, trim, bg_poly, max(2, self._s(2)))

        # Guard Integrity Gauge below HP bar
        gy = hy + bar_h + self._s(5)
        gw_full = int(bar_w * 0.62)
        gx = (bx + bar_w - gw_full) if is_left else bx
        pygame.draw.rect(surf, (14, 12, 24), (gx, gy, gw_full, guard_h))
        gr = clamp(f.guard_gauge / f.MAX_GUARD, 0.0, 1.0)
        gw = int(gw_full * gr)
        gcol = (104, 218, 206) if gr > 0.35 else (246, 112, 54)
        if gw > 0:
            if is_left:
                pygame.draw.rect(surf, gcol, (gx + gw_full - gw, gy + 1, gw, max(1, guard_h - 2)))
            else:
                pygame.draw.rect(surf, gcol, (gx, gy + 1, gw, max(1, guard_h - 2)))
        pygame.draw.rect(surf, GOLD_DARK, (gx, gy, gw_full, guard_h), 1)

        # Round Victory Seals (glowing ruby-and-gold cathedral diamonds!)
        cy = gy + guard_h // 2 + self._s(1)
        for k in range(ROUNDS_TO_WIN):
            won = k < f.rounds_won
            cx = (bx + self._s(18) + k * self._s(26)) if is_left else (bx + bar_w - self._s(18) - k * self._s(26))
            r = self._s(8)
            self._draw_diamond(surf, cx, cy, r, (238, 42, 68) if won else (22, 16, 32), GOLD_LIGHT if won else GOLD_DARK, max(1, self._s(2)))
            if won:
                self._draw_diamond(surf, cx, cy, max(2, r // 2), (255, 224, 170))

    def _draw_witch_time(self, surf, combat):
        """Witch Time overlay: violet screen-edge vignette that breathes, plus a draining gauge under the round timer."""
        n = getattr(combat, "witch_frames", 0)
        if n <= 0:
            return
        W, H = self.width, self.height
        key = (W, H)
        if getattr(self, "_witch_vig_key", None) != key:
            small = pygame.Surface((64, 36), pygame.SRCALPHA)
            for yy in range(36):
                for xx in range(64):
                    d = math.hypot((xx - 31.5) / 32.0, (yy - 17.5) / 18.0)
                    a = max(0.0, min(1.0, (d - 0.55) / 0.65))
                    small.set_at((xx, yy), (120, 40, 210, int(190 * a * a)))
            self._witch_vig = pygame.transform.smoothscale(small, (W, H))
            self._witch_vig_key = key
        pulse = 0.75 + 0.25 * math.sin(combat.time_now * 9.0)
        fade = min(1.0, n / 14.0)
        self._witch_vig.set_alpha(int(255 * pulse * fade))
        surf.blit(self._witch_vig, (0, 0))
        bw, bh = self._s(220), self._s(6)
        x0, y0 = W // 2 - bw // 2, int(self._s(96))
        pygame.draw.rect(surf, (20, 8, 40), (x0 - 2, y0 - 2, bw + 4, bh + 4))
        pygame.draw.rect(surf, (190, 120, 255), (x0, y0, int(bw * n / 84.0), bh))
        self._draw_outlined_text(surf, self.fonts["footer"], "WITCH TIME", (W // 2, y0 + bh + self._s(2)),
                                 (225, 190, 255), align="midtop", thickness=1)

    def _draw_center_timer(self, surf, combat):
        W = self.width
        cx = W // 2
        cy = self._s(52)
        r = self._s(35)
        # Double-rimmed octagonal gothic cathedral clock medallion
        pts = [
            (cx - r, cy - r // 2), (cx - r // 2, cy - r), (cx + r // 2, cy - r), (cx + r, cy - r // 2),
            (cx + r, cy + r // 2), (cx + r // 2, cy + r), (cx - r // 2, cy + r), (cx - r, cy + r // 2),
        ]
        pygame.draw.polygon(surf, (14, 9, 22), pts)
        pygame.draw.polygon(surf, GOLD_MID, pts, max(2, self._s(3)))
        r_in = r - self._s(4)
        pts_in = [
            (cx - r_in, cy - r_in // 2), (cx - r_in // 2, cy - r_in), (cx + r_in // 2, cy - r_in), (cx + r_in, cy - r_in // 2),
            (cx + r_in, cy + r_in // 2), (cx + r_in // 2, cy + r_in), (cx - r_in // 2, cy + r_in), (cx - r_in, cy + r_in // 2),
        ]
        pygame.draw.polygon(surf, CRIMSON_DEEP, pts_in, 1)
        # Top & bottom clock crown studs
        self._draw_diamond(surf, cx, cy - r, self._s(4), CRIMSON_BRIGHT, GOLD_LIGHT, 1)
        self._draw_diamond(surf, cx, cy + r, self._s(4), GOLD_MID, GOLD_LIGHT, 1)

        sec = max(0, int(math.ceil(combat.round_timer)))
        tcol = (255, 76, 88) if sec <= 10 else (254, 244, 232)
        self._draw_outlined_text(surf, self.fonts["timer"], f"{sec:02d}", (cx, cy), tcol, align="center", thickness=2)
        self._draw_outlined_text(
            surf, self.fonts["hud_small"], f"ROUND {combat.round_num}",
            (cx, cy + r + self._s(12)), GOLD_LIGHT, align="center", thickness=1
        )

    def _draw_stigmata_bar(self, surf, f, is_left, time_now):
        W, H = self.width, self.height
        pal = f.palette
        bw = self._s(328)
        bh = self._s(16)
        by = H - self._s(54)
        bx = self._s(26) if is_left else (W - self._s(26) - bw)
        sl = self._s(9)

        ratio = clamp(f.rage / f.MAX_RAGE, 0.0, 1.0)
        full = ratio >= 0.995
        pulse = 0.5 + 0.5 * math.sin(time_now * 9.0)

        # Beveled reliquary gauge polygon
        frame_pts = [(bx + sl, by), (bx + bw, by), (bx + bw - sl, by + bh), (bx, by + bh)] if is_left else \
                    [(bx, by), (bx + bw - sl, by), (bx + bw, by + bh), (bx + sl, by + bh)]
        pygame.draw.polygon(surf, (14, 9, 22), frame_pts)

        fw = int((bw - sl) * ratio)
        if fw > 2:
            if full:
                col = (248, int(112 + 102 * pulse), int(48 + 64 * pulse))
            else:
                col = pal["hud_primary"]
            if is_left:
                fp = [(bx + sl, by + 2), (bx + sl + fw, by + 2), (bx + fw, by + bh - 2), (bx + 2, by + bh - 2)]
            else:
                rx = bx + bw - sl
                fp = [(rx - fw, by + 2), (rx, by + 2), (bx + bw - 2, by + bh - 2), (bx + bw - sl - fw, by + bh - 2)]
            pygame.draw.polygon(surf, col, fp)

        border_col = (255, 226, 138) if full else GOLD_MID
        pygame.draw.polygon(surf, border_col, frame_pts, max(1, self._s(2)))

        lbl = "PENANCE IGNITED  |  LAST RITES [O]" if full else f"STIGMATA  {int(f.rage)}%"
        if is_left:
            self._draw_outlined_text(surf, self.fonts["hud_small"], lbl, (bx + self._s(4), by - self._s(20)), border_col, thickness=1)
        else:
            self._draw_outlined_text(surf, self.fonts["hud_small"], lbl, (bx + bw - self._s(4), by - self._s(20)), border_col, align="topright", thickness=1)

    def _draw_side_callouts(self, surf, f, is_left):
        W = self.width
        x = self._s(34) if is_left else W - self._s(34)
        align = "topleft" if is_left else "topright"

        if f.combo_hits >= 2 and f.combo_timer > 0.0:
            cy = self._s(154)
            self._draw_outlined_text(
                surf, self.fonts["combo_num"], f"{f.combo_hits} HIT",
                (x, cy), f.palette["hud_secondary"], outline=(18, 4, 12), align=align, thickness=3
            )
            self._draw_outlined_text(
                surf, self.fonts["combo_lbl"], f"{f.combo_damage} DAMAGE",
                (x, cy + self._s(48)), GOLD_LIGHT, align=align, thickness=2
            )

        if f.banner_timer > 0.0 and f.banner_text:
            by = self._s(232)
            self._draw_outlined_text(
                surf, self.fonts["menu_small"], f.banner_text,
                (x, by), (255, 218, 118), outline=(22, 6, 14), align=align, thickness=2
            )

    def _draw_announcer_banner(self, surf, text, sub, phase):
        W, H = self.width, self.height
        cy = int(H * 0.41)
        band_h = self._s(98)
        band = pygame.Surface((W, band_h), pygame.SRCALPHA)
        band.fill((12, 5, 16, 185))
        pygame.draw.line(band, (*GOLD_MID, 235), (0, 0), (W, 0), max(2, self._s(2)))
        pygame.draw.line(band, (*CRIMSON_BRIGHT, 210), (0, self._s(4)), (W, self._s(4)), 1)
        pygame.draw.line(band, (*CRIMSON_BRIGHT, 210), (0, band_h - self._s(5)), (W, band_h - self._s(5)), 1)
        pygame.draw.line(band, (*GOLD_MID, 235), (0, band_h - 2), (W, band_h - 2), max(2, self._s(2)))
        surf.blit(band, (0, cy - band_h // 2))

        main_col = GOLD_LIGHT if phase in ("KO_SLOWMO", "MATCH_END") else (254, 246, 242)
        self._draw_outlined_text(surf, self.fonts["banner_big"], text, (W // 2, cy - self._s(12)), main_col, outline=(18, 4, 12), align="center", thickness=3)
        if sub:
            self._draw_outlined_text(surf, self.fonts["banner_sub"], sub, (W // 2, cy + self._s(30)), (236, 176, 184), outline=(14, 4, 10), align="center", thickness=2)

    def draw_pause_overlay(self, surf, pause_sel):
        W, H = self.width, self.height
        dim = pygame.Surface((W, H), pygame.SRCALPHA)
        dim.fill((8, 4, 14, 178))
        surf.blit(dim, (0, 0))

        bw, bh = self._s(370), self._s(236)
        bx, by = (W - bw) // 2, (H - bh) // 2
        pygame.draw.rect(surf, (18, 12, 26), (bx, by, bw, bh))
        pygame.draw.rect(surf, GOLD_MID, (bx, by, bw, bh), max(2, self._s(2)))
        pygame.draw.rect(surf, CRIMSON_DEEP, (bx + self._s(5), by + self._s(5), bw - self._s(10), bh - self._s(10)), 1)

        self._draw_outlined_text(surf, self.fonts["menu"], "PAUSED", (W // 2, by + self._s(28)), GOLD_LIGHT, align="center", thickness=2)
        for idx, lbl in enumerate(("RESUME DUEL", "RETURN TO TITLE")):
            is_sel = (idx == pause_sel)
            ry = by + self._s(94) + idx * self._s(58)
            col = (255, 246, 242) if is_sel else (162, 152, 176)
            if is_sel:
                pygame.draw.rect(surf, (96, 16, 32), (bx + self._s(28), ry - self._s(6), bw - self._s(56), self._s(42)))
                pygame.draw.rect(surf, GOLD_LIGHT, (bx + self._s(28), ry - self._s(6), bw - self._s(56), self._s(42)), 1)
            self._draw_outlined_text(surf, self.fonts["menu_small"], lbl, (W // 2, ry + self._s(14)), col, align="center", thickness=2)
