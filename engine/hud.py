"""Japanese Gothic Arcade HUD, Title Menu, Pause & Victory Overlays (BlazBlue / Soulcalibur / Castlevania aesthetic).

Designed with proportional scaling from 720p so every bar, numeral, and label stays razor-sharp at 480p as well!
"""
import math
import os
import pygame

from engine.config import PALETTES, ROUNDS_TO_WIN, UI_DIR, VERSION, remap_rgb
from engine.math3d import clamp


class GothicHUD:
    """Draws crisp 2D arcade HUD and minimal 2-option Title Menu onto any target PyGame surface."""

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.scale = height / 720.0
        self.fonts = {}
        self.portraits = {}  # palette_idx -> scaled Surface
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
        p = os.path.join(UI_DIR, "portrait_mireille.png")
        try:
            raw = pygame.image.load(p)
            rgb = pygame.Surface(raw.get_size(), 0, 24)
            rgb.blit(raw, (0, 0))
            self._base_portrait = rgb
        except Exception:
            self._base_portrait = None
        self._rebuild_portraits()

    def _rebuild_portraits(self):
        self.portraits.clear()
        if self._base_portrait is None:
            return
        sz = self._s(68)
        scaled = pygame.transform.smoothscale(self._base_portrait, (sz, sz))
        for idx, pal in enumerate(PALETTES):
            if idx == 0:
                self.portraits[idx] = scaled.copy()
            else:
                surf = scaled.copy()
                # Subtle stylized accent rim & hair-shift tint for mirror match instant recognition
                hair_rule = pal["mat_shift"].get("M_hair")
                w, h = surf.get_size()
                surf.lock()
                for y in range(h):
                    for x in range(w):
                        r, g, b, *rest = surf.get_at((x, y))
                        # Shift deep blue hair & dark crimson shoulder stripes to match P2/P3/P4 palette
                        if b > r + 14 and b > g + 8 and hair_rule:
                            r, g, b = remap_rgb(r, g, b, hair_rule)
                        elif r > g + 26 and r > b + 20 and y > h * 0.65:
                            arm_rule = pal["mat_shift"].get("M_arm")
                            if arm_rule:
                                r, g, b = remap_rgb(r, g, b, arm_rule)
                        surf.set_at((x, y), (r, g, b))
                surf.unlock()
                self.portraits[idx] = surf

    def _rebuild_fonts(self):
        # Prefer serif/gothic-friendly system fonts available on Windows 10 & Linux, graceful fallback
        serif_candidates = ["georgia", "garamond", "timesnewroman", "dejavuserif", "liberationserif"]
        sans_candidates = ["impact", "trebuchetms", "segoeui", "arial", "dejavusans"]

        def pick(cands, size, bold=True):
            px = max(11, int(round(size * self.scale)))
            for name in cands:
                matched = pygame.font.match_font(name, bold=bold)
                if matched:
                    return pygame.font.Font(matched, px)
            return pygame.font.Font(None, px)

        self.fonts["title_big"] = pick(serif_candidates, 56, True)
        self.fonts["title_sub"] = pick(sans_candidates, 18, True)
        self.fonts["menu"] = pick(serif_candidates, 30, True)
        self.fonts["menu_small"] = pick(sans_candidates, 18, True)
        self.fonts["hud_name"] = pick(serif_candidates, 22, True)
        self.fonts["hud_small"] = pick(sans_candidates, 15, True)
        self.fonts["timer"] = pick(serif_candidates, 42, True)
        self.fonts["banner_big"] = pick(serif_candidates, 64, True)
        self.fonts["banner_sub"] = pick(sans_candidates, 22, True)
        self.fonts["combo_num"] = pick(sans_candidates, 48, True)
        self.fonts["combo_lbl"] = pick(sans_candidates, 18, True)
        self.fonts["footer"] = pick(sans_candidates, 15, False)

    def _draw_outlined_text(self, surf, font, text, pos, color, outline=(8, 4, 12), align="topleft", thickness=2):
        th = max(1, int(round(thickness * self.scale)))
        base = font.render(text, True, color)
        out = font.render(text, True, outline)
        rect = base.get_rect()
        setattr(rect, align, pos)
        for ox, oy in ((-th, 0), (th, 0), (0, -th), (0, th), (-th, -th), (th, -th), (-th, th), (th, th)):
            surf.blit(out, (rect.x + ox, rect.y + oy))
        surf.blit(base, rect)
        return rect

    # --------------------------------------------------------------------------
    # TITLE / MAIN MENU (STRICTLY TWO OPTIONS: PLAYER VS CPU & CPU VS CPU)
    # --------------------------------------------------------------------------
    def draw_title_menu(self, surf, selected_idx, p1_pal_idx, p2_pal_idx, time_now, mode_tag):
        W, H = self.width, self.height

        # Sleek left-side dark gothic gradient scrim so text pops crisply over the live 3D cathedral
        panel_w = int(W * 0.50)
        scrim = pygame.Surface((panel_w, H), pygame.SRCALPHA)
        for x in range(0, panel_w, 4):
            a = int(205 * max(0.0, 1.0 - (x / float(panel_w)) ** 1.6))
            pygame.draw.rect(scrim, (10, 6, 16, a), (x, 0, 4, H))
        surf.blit(scrim, (0, 0))

        # Subtle gothic crimson accent vertical blade line on left margin
        mx = self._s(52)
        pygame.draw.line(surf, (190, 28, 52), (mx - self._s(18), self._s(88)), (mx - self._s(18), H - self._s(92)), max(2, self._s(3)))
        pygame.draw.circle(surf, (255, 65, 90), (mx - self._s(18), self._s(88)), self._s(5))

        # Game Emblem Title
        self._draw_outlined_text(
            surf, self.fonts["title_big"], "QUEEN'S",
            (mx, self._s(92)), (250, 236, 240), outline=(22, 6, 14), thickness=3
        )
        self._draw_outlined_text(
            surf, self.fonts["title_big"], "BATTLEGROUND",
            (mx, self._s(148)), (235, 38, 66), outline=(14, 4, 10), thickness=3
        )

        # Crimson divider + version tag
        div_y = self._s(216)
        pygame.draw.line(surf, (220, 38, 64), (mx, div_y), (mx + self._s(430), div_y), max(1, self._s(2)))
        self._draw_outlined_text(
            surf, self.fonts["title_sub"],
            f"CATHEDRAL OF THE BLOOD MOON  |  PRE-ALPHA v{VERSION}",
            (mx, div_y + self._s(10)), (208, 186, 200), thickness=1
        )

        # STRICTLY TWO MAIN MENU OPTIONS (per specification)
        options = [
            ("PLAYER VS CPU", "DUEL AGAINST AI SOVEREIGN"),
            ("CPU VS CPU", "SPECTATE AI SHOWDOWN"),
        ]
        pulse = 0.5 + 0.5 * math.sin(time_now * 6.0)
        y_base = self._s(304)
        step_y = self._s(94)

        for idx, (label, desc) in enumerate(options):
            is_sel = (idx == selected_idx)
            by = y_base + idx * step_y
            bw = self._s(400)
            bh = self._s(68)
            box = pygame.Surface((bw, bh), pygame.SRCALPHA)
            if is_sel:
                bg_a = int(175 + 35 * pulse)
                pts = [(0, 0), (bw - self._s(18), 0), (bw, bh // 2), (bw - self._s(18), bh), (0, bh)]
                pygame.draw.polygon(box, (110, 14, 30, bg_a), pts)
                pygame.draw.polygon(box, (255, 72, 96, 240), pts, max(2, self._s(2)))
                # Glowing inner blade flare
                pygame.draw.rect(box, (255, 160, 175, 220), (0, 0, self._s(7), bh))
            else:
                pts = [(0, 0), (bw - self._s(18), 0), (bw, bh // 2), (bw - self._s(18), bh), (0, bh)]
                pygame.draw.polygon(box, (22, 16, 30, 145), pts)
                pygame.draw.polygon(box, (92, 68, 98, 170), pts, 1)
            surf.blit(box, (mx, by))

            txt_col = (255, 246, 248) if is_sel else (178, 165, 186)
            sub_col = (255, 175, 186) if is_sel else (126, 114, 138)
            if is_sel:
                # Crisp drawn crimson gothic chevron indicator (zero missing-glyph risk!)
                cx_a = mx + self._s(20)
                cy_a = by + self._s(26)
                ar = self._s(7)
                pygame.draw.polygon(surf, (255, 195, 205), [(cx_a, cy_a - ar), (cx_a + ar + self._s(3), cy_a), (cx_a, cy_a + ar)])
            self._draw_outlined_text(
                surf, self.fonts["menu"], label,
                (mx + self._s(40), by + self._s(10)), txt_col, thickness=2
            )
            self._draw_outlined_text(
                surf, self.fonts["hud_small"], desc,
                (mx + self._s(42), by + self._s(44)), sub_col, thickness=1
            )

        # Compact Mirror Color Selector Strip (cycles live on 3D Vespera preview!)
        pal_y = self._s(516)
        p1_pal = PALETTES[p1_pal_idx]
        p2_pal = PALETTES[p2_pal_idx]
        pbar = pygame.Surface((self._s(445), self._s(64)), pygame.SRCALPHA)
        pygame.draw.rect(pbar, (18, 12, 26, 175), (0, 0, pbar.get_width(), pbar.get_height()))
        pygame.draw.rect(pbar, (125, 42, 64, 210), (0, 0, pbar.get_width(), pbar.get_height()), 1)
        surf.blit(pbar, (mx, pal_y))

        self._draw_outlined_text(
            surf, self.fonts["hud_small"], "VESPERA COLOR STYLE  [LEFT / RIGHT TO CYCLE]",
            (mx + self._s(14), pal_y + self._s(8)), (195, 178, 205), thickness=1
        )
        # P1 color swatch
        pygame.draw.rect(surf, p1_pal["hud_primary"], (mx + self._s(14), pal_y + self._s(34), self._s(14), self._s(14)))
        self._draw_outlined_text(
            surf, self.fonts["menu_small"], f"1P: {p1_pal['short']}",
            (mx + self._s(34), pal_y + self._s(31)), p1_pal["hud_secondary"], thickness=1
        )
        # P2 color swatch
        pygame.draw.rect(surf, p2_pal["hud_primary"], (mx + self._s(226), pal_y + self._s(34), self._s(14), self._s(14)))
        self._draw_outlined_text(
            surf, self.fonts["menu_small"], f"2P: {p2_pal['short']}",
            (mx + self._s(246), pal_y + self._s(31)), p2_pal["hud_secondary"], thickness=1
        )

        # Clean bottom arcade prompt bar
        bar_h = self._s(40)
        foot = pygame.Surface((W, bar_h), pygame.SRCALPHA)
        foot.fill((10, 6, 16, 195))
        pygame.draw.line(foot, (165, 32, 54, 210), (0, 0), (W, 0), 1)
        surf.blit(foot, (0, H - bar_h))

        controls = "UP/DOWN: Select   ENTER/J: Start   LEFT/RIGHT: Color   F2: 480p/720p   F3: GL/SW   M: Mute   ESC: Quit"
        self._draw_outlined_text(
            surf, self.fonts["footer"], controls,
            (self._s(24), H - bar_h + self._s(11)), (215, 204, 224), thickness=1
        )
        self._draw_outlined_text(
            surf, self.fonts["footer"], mode_tag,
            (W - self._s(22), H - bar_h + self._s(11)), (255, 128, 145), align="topright", thickness=1
        )

    # --------------------------------------------------------------------------
    # IN-GAME FIGHTING HUD (480p & 720p CRYSTAL CLARITY)
    # --------------------------------------------------------------------------
    def draw_battle_hud(self, surf, combat, mode_tag, fps):
        W, H = self.width, self.height
        p1, p2 = combat.p1, combat.p2

        # 1. Top Health Bars, Portraits, Guard Gauges, Round Crystals & Center Timer
        self._draw_fighter_top_bar(surf, p1, is_left=True)
        self._draw_fighter_top_bar(surf, p2, is_left=False)
        self._draw_center_timer(surf, combat)

        # 2. Bottom Blood Rage Overdrive Gauges + Compact Combat Controls Legend
        self._draw_rage_bar(surf, p1, is_left=True, time_now=combat.time_now)
        self._draw_rage_bar(surf, p2, is_left=False, time_now=combat.time_now)

        # 3. Stylish Combo Counters & Tactical Callouts (Counter / Guard Impact / Guard Crush!)
        self._draw_side_callouts(surf, p1, is_left=True)
        self._draw_side_callouts(surf, p2, is_left=False)

        # 4. Center Dramatic Announcer Banner (ROUND 1 / ENGAGE! / BLADE CLASH! / K.O.!)
        if combat.announcer_timer > 0.0 and combat.announcer_text:
            self._draw_announcer_banner(surf, combat.announcer_text, combat.announcer_sub, combat.phase)

        # 5. Match End Rematch Prompt
        if combat.phase == "MATCH_END":
            prompt = (
                "CPU VS CPU - NEXT MATCH STARTING...   [ESC: TITLE]"
                if combat.cpu_vs_cpu
                else "[ENTER / J] REMATCH   |   [ESC] RETURN TO TITLE"
            )
            pw = self._s(580)
            ph = self._s(42)
            box = pygame.Surface((pw, ph), pygame.SRCALPHA)
            box.fill((12, 6, 18, 200))
            pygame.draw.rect(box, (230, 44, 72, 230), (0, 0, pw, ph), max(1, self._s(2)))
            surf.blit(box, (W // 2 - pw // 2, H - self._s(126)))
            self._draw_outlined_text(
                surf, self.fonts["menu_small"], prompt,
                (W // 2, H - self._s(105)), (255, 240, 244), align="center", thickness=2
            )

        # 6. Bottom Unobtrusive Move Hint & FPS/Backend Pill
        hint = "WASD:8-Way  J:Light(x3)  K:Heavy  L:GuardBreak  U:Special  I:Guard/Parry  O:Overdrive  Shift:Dash  Space:Jump"
        if combat.cpu_vs_cpu:
            hint = "CPU VS CPU SPECTATOR MODE  |  F2: 480p/720p  |  F3: GL/SW  |  M: Mute  |  ESC: Title"
        self._draw_outlined_text(
            surf, self.fonts["footer"], hint,
            (W // 2, H - self._s(16)), (185, 174, 198), align="center", thickness=1
        )
        self._draw_outlined_text(
            surf, self.fonts["footer"], f"{mode_tag} {int(fps)}FPS",
            (W - self._s(14), self._s(6)), (165, 152, 182), align="topright", thickness=1
        )

    def _draw_fighter_top_bar(self, surf, f, is_left):
        W = self.width
        pal = f.palette
        top_y = self._s(22)
        port_sz = self._s(68)
        bar_w = self._s(455)
        bar_h = self._s(26)
        guard_h = self._s(7)
        slant = self._s(14)

        if is_left:
            px = self._s(20)
            bx = px + port_sz + self._s(10)
        else:
            px = W - self._s(20) - port_sz
            bx = px - self._s(10) - bar_w

        # Portrait diamond-beveled gothic frame
        pframe = pygame.Rect(px, top_y, port_sz, port_sz)
        pygame.draw.rect(surf, (14, 10, 22), pframe)
        port = self.portraits.get(f.palette_idx)
        if port is not None:
            surf.blit(port, pframe.topleft)
        pygame.draw.rect(surf, pal["hud_primary"], pframe, max(2, self._s(3)))
        pygame.draw.rect(surf, (245, 228, 232), pframe.inflate(-self._s(4), -self._s(4)), 1)

        # Character Name + CPU/1P tag + Palette short tag
        role = "CPU" if f.is_cpu else "1P"
        label = f"{f.name}  [{pal['short']}]" if is_left else f"[{pal['short']}]  {f.name}"
        if is_left:
            self._draw_outlined_text(surf, self.fonts["hud_name"], label, (bx, top_y - self._s(2)), (250, 240, 244), thickness=2)
            self._draw_outlined_text(surf, self.fonts["hud_small"], role, (bx + bar_w, top_y + self._s(4)), pal["hud_secondary"], align="topright", thickness=1)
        else:
            self._draw_outlined_text(surf, self.fonts["hud_name"], label, (bx + bar_w, top_y - self._s(2)), (250, 240, 244), align="topright", thickness=2)
            self._draw_outlined_text(surf, self.fonts["hud_small"], role, (bx, top_y + self._s(4)), pal["hud_secondary"], thickness=1)

        # Slanted Health Bar (drains cleanly toward center timer!)
        hy = top_y + self._s(27)
        hp_ratio = clamp(f.hp / f.MAX_HP, 0.0, 1.0)
        tr_ratio = clamp(f.hp_trail / f.MAX_HP, 0.0, 1.0)

        def slanted_poly(x0, w_cur, y0, h_cur, fill_from_right):
            if w_cur <= 1:
                return None
            if not fill_from_right:
                # Left bar drains from left -> right? Actually classic fighting games drain toward center!
                # Fill anchored on center edge (right side of P1 bar)!
                rx = x0 + bar_w
                lx = rx - w_cur
                return [(lx + slant, y0), (rx, y0), (rx - slant, y0 + h_cur), (lx, y0 + h_cur)]
            else:
                # Right bar anchored on center edge (left side of P2 bar)!
                lx = x0
                rx = lx + w_cur
                return [(lx, y0), (rx - slant, y0), (rx, y0 + h_cur), (lx + slant, y0 + h_cur)]

        # Dark metallic trough
        bg_poly = slanted_poly(bx, bar_w, hy, bar_h, not is_left)
        pygame.draw.polygon(surf, (18, 12, 26), bg_poly)

        # Trailing red/gold damage indicator
        tw = int(bar_w * tr_ratio)
        if tw > 2:
            t_poly = slanted_poly(bx, tw, hy + 2, bar_h - 4, not is_left)
            if t_poly:
                pygame.draw.polygon(surf, (235, 165, 38), t_poly)

        # Active vibrant HP fill (shifts bright crimson warning under 25% HP!)
        hw = int(bar_w * hp_ratio)
        if hw > 2:
            h_poly = slanted_poly(bx, hw, hy + 2, bar_h - 4, not is_left)
            fill_col = (242, 34, 58) if hp_ratio < 0.25 else pal["hud_primary"]
            hi_col = (255, 155, 168) if hp_ratio < 0.25 else pal["hud_secondary"]
            if h_poly:
                pygame.draw.polygon(surf, fill_col, h_poly)
                # Crisp anime top highlight stripe
                top_strip = slanted_poly(bx, hw, hy + 2, max(2, (bar_h - 4) // 3), not is_left)
                if top_strip:
                    pygame.draw.polygon(surf, hi_col, top_strip)

        # Metallic gothic border
        pygame.draw.polygon(surf, (235, 220, 232), bg_poly, max(2, self._s(2)))

        # Guard Gauge (directly below HP bar)
        gy = hy + bar_h + self._s(4)
        gw_full = int(bar_w * 0.62)
        gx = (bx + bar_w - gw_full) if is_left else bx
        pygame.draw.rect(surf, (16, 14, 26), (gx, gy, gw_full, guard_h))
        gr = clamp(f.guard_gauge / f.MAX_GUARD, 0.0, 1.0)
        gw = int(gw_full * gr)
        gcol = (90, 232, 200) if gr > 0.35 else (255, 110, 50)
        if gw > 0:
            if is_left:
                pygame.draw.rect(surf, gcol, (gx + gw_full - gw, gy + 1, gw, max(1, guard_h - 2)))
            else:
                pygame.draw.rect(surf, gcol, (gx, gy + 1, gw, max(1, guard_h - 2)))
        pygame.draw.rect(surf, (130, 125, 155), (gx, gy, gw_full, guard_h), 1)

        # Round Win Crystals (Soulcalibur diamond seals!)
        cy = gy + guard_h // 2
        for k in range(ROUNDS_TO_WIN):
            won = k < f.rounds_won
            if is_left:
                cx = bx + self._s(16) + k * self._s(26)
            else:
                cx = bx + bar_w - self._s(16) - k * self._s(26)
            r = self._s(8)
            dia = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
            pygame.draw.polygon(surf, (255, 58, 86) if won else (24, 18, 34), dia)
            pygame.draw.polygon(surf, (255, 224, 150) if won else (130, 112, 148), dia, max(1, self._s(2)))

    def _draw_center_timer(self, surf, combat):
        W = self.width
        cx = W // 2
        cy = self._s(52)
        r = self._s(34)
        # Octagonal gothic medallion
        pts = [
            (cx - r, cy - r // 2), (cx - r // 2, cy - r), (cx + r // 2, cy - r), (cx + r, cy - r // 2),
            (cx + r, cy + r // 2), (cx + r // 2, cy + r), (cx - r // 2, cy + r), (cx - r, cy + r // 2),
        ]
        pygame.draw.polygon(surf, (16, 10, 24), pts)
        pygame.draw.polygon(surf, (225, 44, 72), pts, max(2, self._s(3)))

        sec = max(0, int(math.ceil(combat.round_timer)))
        tcol = (255, 78, 92) if sec <= 10 else (255, 242, 232)
        self._draw_outlined_text(
            surf, self.fonts["timer"], f"{sec:02d}",
            (cx, cy), tcol, align="center", thickness=2
        )
        self._draw_outlined_text(
            surf, self.fonts["hud_small"], f"ROUND {combat.round_num}",
            (cx, cy + r + self._s(10)), (225, 198, 212), align="center", thickness=1
        )

    def _draw_rage_bar(self, surf, f, is_left, time_now):
        W, H = self.width, self.height
        pal = f.palette
        bw = self._s(320)
        bh = self._s(16)
        by = H - self._s(56)
        bx = self._s(28) if is_left else (W - self._s(28) - bw)

        ratio = clamp(f.rage / f.MAX_RAGE, 0.0, 1.0)
        full = ratio >= 0.995
        pulse = 0.5 + 0.5 * math.sin(time_now * 10.0)

        pygame.draw.rect(surf, (16, 10, 24), (bx, by, bw, bh))
        fw = int(bw * ratio)
        if fw > 1:
            if full:
                col = (255, int(115 + 110 * pulse), int(48 + 70 * pulse))
            else:
                col = pal["hud_primary"]
            if is_left:
                pygame.draw.rect(surf, col, (bx + 1, by + 1, fw - 2, bh - 2))
            else:
                pygame.draw.rect(surf, col, (bx + bw - fw + 1, by + 1, fw - 2, bh - 2))

        border_col = (255, 224, 130) if full else (188, 162, 196)
        pygame.draw.rect(surf, border_col, (bx, by, bw, bh), max(1, self._s(2)))

        lbl = "OVERDRIVE READY! [O]" if full else f"BLOOD RAGE  {int(f.rage)}%"
        if is_left:
            self._draw_outlined_text(surf, self.fonts["hud_small"], lbl, (bx, by - self._s(20)), border_col, thickness=1)
        else:
            self._draw_outlined_text(surf, self.fonts["hud_small"], lbl, (bx + bw, by - self._s(20)), border_col, align="topright", thickness=1)

    def _draw_side_callouts(self, surf, f, is_left):
        W = self.width
        x = self._s(36) if is_left else W - self._s(36)
        align = "topleft" if is_left else "topright"

        if f.combo_hits >= 2 and f.combo_timer > 0.0:
            cy = self._s(156)
            self._draw_outlined_text(
                surf, self.fonts["combo_num"], f"{f.combo_hits} HIT!",
                (x, cy), f.palette["hud_secondary"], outline=(18, 4, 12), align=align, thickness=3
            )
            self._draw_outlined_text(
                surf, self.fonts["combo_lbl"], f"{f.combo_damage} DMG",
                (x, cy + self._s(48)), (255, 220, 140), align=align, thickness=2
            )

        if f.banner_timer > 0.0 and f.banner_text:
            by = self._s(236)
            self._draw_outlined_text(
                surf, self.fonts["menu_small"], f.banner_text,
                (x, by), (255, 215, 95), outline=(22, 6, 14), align=align, thickness=2
            )

    def _draw_announcer_banner(self, surf, text, sub, phase):
        W, H = self.width, self.height
        cy = int(H * 0.41)
        band_h = self._s(96)
        band = pygame.Surface((W, band_h), pygame.SRCALPHA)
        band.fill((14, 4, 14, 175))
        pygame.draw.line(band, (235, 38, 66, 235), (0, 0), (W, 0), max(2, self._s(3)))
        pygame.draw.line(band, (235, 38, 66, 235), (0, band_h - 2), (W, band_h - 2), max(2, self._s(3)))
        surf.blit(band, (0, cy - band_h // 2))

        main_col = (255, 236, 175) if phase in ("KO_SLOWMO", "MATCH_END") else (255, 245, 248)
        self._draw_outlined_text(
            surf, self.fonts["banner_big"], text,
            (W // 2, cy - self._s(10)), main_col, outline=(28, 4, 12), align="center", thickness=3
        )
        if sub:
            self._draw_outlined_text(
                surf, self.fonts["banner_sub"], sub,
                (W // 2, cy + self._s(30)), (242, 92, 114), outline=(14, 4, 10), align="center", thickness=2
            )

    def draw_pause_overlay(self, surf, pause_sel):
        W, H = self.width, self.height
        dim = pygame.Surface((W, H), pygame.SRCALPHA)
        dim.fill((8, 4, 14, 185))
        surf.blit(dim, (0, 0))

        bw, bh = self._s(380), self._s(230)
        bx, by = W // 2 - bw // 2, H // 2 - bh // 2
        pygame.draw.rect(surf, (18, 12, 28), (bx, by, bw, bh))
        pygame.draw.rect(surf, (230, 42, 68), (bx, by, bw, bh), max(2, self._s(3)))

        self._draw_outlined_text(
            surf, self.fonts["menu"], "PAUSED",
            (W // 2, by + self._s(38)), (255, 240, 244), align="center", thickness=2
        )
        items = ["RESUME MATCH", "RETURN TO TITLE"]
        for i, lbl in enumerate(items):
            sel = (i == pause_sel)
            iy = by + self._s(106 + i * 54)
            col = (255, 110, 130) if sel else (186, 174, 198)
            prefix = "> " if sel else "  "
            self._draw_outlined_text(
                surf, self.fonts["menu_small"], prefix + lbl,
                (W // 2, iy), col, align="center", thickness=2
            )
