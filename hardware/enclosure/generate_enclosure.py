"""
Hearth Fall Detection (ESP32-S3-N16R8 v1.0)
Architectural Up-and-Down Wall-Sconce 3D-Printable Enclosure Generator

Right-Handed Front-Facing Coordinate Alignment (matches KiCad F.Cu facing room +Y):
- +X = Left side  (USB-C J2, Buzzer vents, 4S1P Battery Tray + bottom wire exit over J10)
- -X = Right side (Rear 220VAC entry aligned to J1, HLK-20M05 HV zone, thermal vents)
- +Y = Wall (Y=0) -> Room Front (Y=D)
- +Z = Bottom (Z=0) -> Top (Z=H)

Verified Hardware Dimensions:
- PCB: 136.0 x 110.0 x 1.6 mm (H1..H4 M3 mounting holes @ exact KiCad coords)
- Elevated PCB mounting (PCB_Y_BACK = 33.0 mm via 5 mm boss + 25 mm M3 brass standoffs)
- Integrated 4S1P 18650 Heat-Shrink Battery Compartment on Backplate: 70.8 x 64.6 x 22.8 mm
  with L-shaped HV isolation barrier enclosing the lower-right 220VAC zone (Z=46..82)
- Dual 24-LED WS2812B RGB Rings: ID = 72.0 mm, OD = 86.0 mm (15-deg wall-tilted solid-center holder)
- Front Sensors:
  * PIR AM312: stepped 2-diameter mount (Ø10.4 mm outer dome hole + Ø12.6 mm inner flange seat)
  * VL53L0/1XV2: 25.0 x 10.7 mm (2-hole purple board) @ 20-deg down + bottom-aligned 6P wire exit
  * HLK-LD2410C: 22.0 x 16.0 mm (5-pin 2.54 mm) @ 20-deg down + bottom-aligned 5P wire exit
  * Accessible Extra-Large Touch Zone: 112 x 40 mm (1.2 mm thin) copper-tape pocket + 106 x 34 mm
    tactile front pill outline + wide backing pad for copper tape & small red TTP223 (15 x 11 mm)
"""

import os
import math
import numpy as np
import manifold3d as m3d
import trimesh
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
os.makedirs(OUT_DIR, exist_ok=True)

# =============================================================================
# GLOBAL PARAMETRIC DIMENSIONS (mm)
# =============================================================================
W = 148.0          # Outer width  (X in [-74, +74]; +X = Left, -X = Right facing front)
D = 112.0          # Outer depth  (Y in [0, 112];  Y = 0 = Wall/Back, Y = 112 = Front)
H = 198.0          # Outer height of shell (Z in [0, 198])
WALL_SIDE = 3.0
WALL_FRONT = 2.4
WALL_END = 2.8
BACK_T = 3.0
CORNER_R = 8.0
FRONT_BEVEL = 3.0
REAR_CHAMFER = 1.0

# Diffuser wall-wash style: "flat" (flush + 04b black mask), "scoop", or "louver"
DIFFUSER_STYLE = "flat"
USE_MASK = False   # False: plain flush diffuser, no black room-side mask (04b not generated)
MASK_EDGE_Y = 0.0  # (only if USE_MASK) black mask covers room side y > MASK_EDGE_Y

# Select exact ToF breakout board variant (measure with calipers before printing!):
# - "GY-VL53L0XV2"      : Purple 2-hole board VL53L0/1XV2 (25.0 x 10.7 mm)
# - "GY-VL53L0XV2_WIDE" : Slightly wider purple batch with black cap (25.0 x 12.2 mm)
# - "MINI_13x10"        : Tiny purple board without ears (13.3 x 10.5 mm)
# - "SQUARE_20x22"      : Square blue/black board (20.0 x 22.0 mm)
TOF_VARIANT = "GY-VL53L0XV2"

TOF_PRESETS = {
    # (pocket_w, pocket_h, rear_cut_w, rear_cut_h, rear_cut_z_offset)
    "GY-VL53L0XV2":      (25.5, 11.2, 17.4,  8.8, -1.2),
    "GY-VL53L0XV2_WIDE": (25.5, 12.6, 17.4, 10.0, -1.3),
    "MINI_13x10":        (13.8, 11.0, 13.8,  5.6, -2.7),
    "SQUARE_20x22":      (20.5, 22.5, 16.8, 16.5,  0.0),
}
TOF_W, TOF_H, TOF_PIN_W, TOF_PIN_H, TOF_PIN_DZ = TOF_PRESETS[TOF_VARIANT]

# Select exact Radar board variant:
# - "LD2410C" : 22.0 x 16.0 mm (5 pins @ 2.54 mm pitch) — confirmed hardware
# - "LD2410B" : 35.0 x  7.0 mm (5 pins @ 1.27 mm pitch)
RADAR_VARIANT = "LD2410C"

RADAR_PRESETS = {
    # (pocket_w, pocket_h, rear_cut_w, rear_cut_h, rear_cut_z_offset)
    "LD2410C": (22.6, 16.5, 17.6, 14.2, -1.1),
    "LD2410B": (35.6,  7.6, 26.0,  6.2,  0.0),
}
RAD_W, RAD_H, RAD_PIN_W, RAD_PIN_H, RAD_PIN_DZ = RADAR_PRESETS[RADAR_VARIANT]

# PCB geometry (136.0 x 110.0 x 1.6 mm) elevated on 30 mm total height (5 mm boss + 25 mm M3 brass standoff)
PCB_W = 136.0
PCB_H = 110.0
PCB_Z_TOP = 154.0
PCB_Z_BOT = 44.0
STANDOFF_H = 30.0                 # 5 mm boss + 25 mm M3 standoff -> 6.2 mm clearance above battery tray
PCB_Y_BACK = BACK_T + STANDOFF_H  # 33.0 mm
PCB_T = 1.6

# KiCad mapping (F.Cu facing +Y): X_lamp = 146.0 - X_kicad, Z_lamp = 201.66 - Y_kicad
PCB_HOLES = [
    ( 63.50, 149.50),  # H1 (Top-Left,     KiCad 82.5,  52.16)
    (-63.50, 149.50),  # H2 (Top-Right,    KiCad 209.5, 52.16)
    ( 63.50,  48.50),  # H3 (Bottom-Left,  KiCad 82.5, 153.16)
    (-63.50,  48.50),  # H4 (Bottom-Right, KiCad 209.5,153.16)
]

# J2 (USB-C) on Left wall (+X) & J1 (220VAC) on Right side (-X, rear backplate)
USB_Z = 120.00                    # KiCad Y=81.66 -> Z=120.00
USB_Y = PCB_Y_BACK + PCB_T + 1.6  # 36.2 mm
AC_X  = -59.50                    # KiCad X=206.0 -> X=-60.0 (inset 0.5 mm)
AC_Z  =  69.00                    # KiCad Y=132.7 -> Z=68.96

# Dual 24-LED WS2812B RGB Ring: OD = 86.0 mm, ID = 72.0 mm
RGB_ID = 72.0
RGB_OD = 86.0
RGB_TOL = 0.35
RING_Y = 52.0
APERTURE_D = RGB_OD + 2.5  # 88.5 mm

# LED ring tilt: ring + holder tilted 15 deg toward WALL (-Y); flat diffuser stays flush in aperture
LED_TILT_DEG = 15.0
HOLDER_PLENUM = 4.0
HOLDER_SLAB_T = 2.6
R_WELL = RGB_OD / 2.0 + RGB_TOL
if LED_TILT_DEG > 0:
    _T = math.tan(math.radians(LED_TILT_DEG))
    HOLDER_ZF0 = HOLDER_PLENUM + R_WELL * _T
    HOLDER_H = math.ceil(HOLDER_ZF0 + R_WELL * _T + HOLDER_SLAB_T / math.cos(math.radians(LED_TILT_DEG)) + 1.0)
    HOLDER_EAR_T = 4.0
else:
    HOLDER_ZF0, HOLDER_H, HOLDER_EAR_T = 0.0, 13.1, 3.0
BOSS_TIP = 1.3 + HOLDER_H - HOLDER_EAR_T - 0.2

# Integrated 4S1P 18650 Heat-Shrink Battery Pack: 70.8 x 64.6 x 22.8 mm (Left-Center, +X)
BAT_PACK_L = 70.8
BAT_PACK_W = 64.6
BAT_PACK_H = 22.8
BAT_FIT_TOL = 0.7
BAT_CX = 18.0      # Inner X in [-17.75 .. +53.75], outer X in [-20.35 .. +56.35]
BAT_CZ = 119.0     # Inner Z in [ 86.35 .. 151.65], outer Z in [ 83.75 .. 154.25] (well above HLK-20M05!)

# PIR AM312 stepped dimensions (Ø10.0 mm Fresnel dome + Ø12.0 mm base flange)
PIR_DOME_D   = 10.4
PIR_FLANGE_D = 12.6

# Extra-large Accessible Touch Zone (elderly / reduced-mobility users: big, low, forgiving target)
# Inner thinned pocket (1.2 mm wall): 112 x 40 mm  -> Z in [19, 59], X in [-56, +56]   (was 60 x 34 mm, ~2.3x area)
# Debossed tactile pill outline:      106 x 34 mm  (3 mm inside the pocket edge)
# Use ~108 x 36 mm copper foil tape inside; TTP223 module sits in the centre clamp of the cradle.
TOUCH_POCKET_W = 112.0
TOUCH_POCKET_H = 40.0
TOUCH_OUTER_W  = 106.0
TOUCH_OUTER_H  = 34.0
TOUCH_Z        = 39.0

# Buzzer module on J9 (KiCad: X=82.5 -> X_lamp=+63.5, Z=105..110) -> acoustic grille on LEFT wall (+X)
BUZZER_Z = 104.0
BUZZER_Y = 50.0

# Mounting coordinates
SIDE_SCREW_Y = 8.5
SIDE_SCREW_ZS = [26.0, 172.0]
LED_EAR_OFF = 36.0
SENSOR_BOSS_XS = [-22.0, 22.0]
SENSOR_BOSS_ZS = [64.0, 136.0]


# =============================================================================
# GEOMETRY HELPERS
# =============================================================================
def box(sx, sy, sz, cx=0.0, cy=0.0, cz=0.0):
    return m3d.Manifold.cube([sx, sy, sz], center=True).translate([cx, cy, cz])


def cyl_z(r, h, cx=0.0, cy=0.0, cz=0.0, seg=96):
    return m3d.Manifold.cylinder(h, r, r, seg, center=True).translate([cx, cy, cz])


def cyl_x(r, h, cx=0.0, cy=0.0, cz=0.0, seg=64):
    return m3d.Manifold.cylinder(h, r, r, seg, center=True).rotate([0, 90, 0]).translate([cx, cy, cz])


def cyl_y(r, h, cx=0.0, cy=0.0, cz=0.0, seg=64):
    return m3d.Manifold.cylinder(h, r, r, seg, center=True).rotate([90, 0, 0]).translate([cx, cy, cz])


def rounded_box_y(sx, sy, sz, r, cx=0.0, cy=0.0, cz=0.0, seg=48):
    """Extrudes an X-Z rounded rectangle along +Y."""
    r = max(0.2, min(r, sx / 2.0 - 0.1, sz / 2.0 - 0.1))
    dx = sx / 2.0 - r
    dz = sz / 2.0 - r
    pts = []
    n_arc = max(4, seg // 4)
    for (kx, kz, a0) in [(dx, dz, 0), (-dx, dz, 90), (-dx, -dz, 180), (dx, -dz, 270)]:
        for i in range(n_arc + 1):
            ang = math.radians(a0 + 90.0 * i / n_arc)
            pts.append([kx + r * math.cos(ang), kz + r * math.sin(ang)])
    cs = m3d.CrossSection([pts])
    return m3d.Manifold.extrude(cs, sy).rotate([90.0, 0.0, 0.0]).translate([cx, cy + sy / 2.0, cz])


def rounded_outer_body(w, d, h, corner_r, front_bevel=3.0, rear_chamfer=1.0, seg=48):
    eps = 0.08
    slices = []
    slices.append(rounded_box_y(w - 2 * rear_chamfer, eps, h - 2 * rear_chamfer, corner_r - rear_chamfer, 0.0, eps / 2.0, h / 2.0, seg=seg))
    slices.append(rounded_box_y(w, eps, h, corner_r, 0.0, rear_chamfer, h / 2.0, seg=seg))

    y_start = d - front_bevel
    lead_in = min(1.0, front_bevel * 0.35)
    arc_span = front_bevel - lead_in
    r_arc = arc_span / math.sin(math.radians(45.0))
    n_steps = 7
    for i in range(n_steps + 1):
        ang = math.radians(45.0 * i / n_steps)
        yy = y_start + r_arc * math.sin(ang)
        ins = r_arc * (1.0 - math.cos(ang))
        slices.append(rounded_box_y(w - 2 * ins, eps, h - 2 * ins, corner_r - ins, 0.0, yy, h / 2.0, seg=seg))
    ins_end = r_arc * (1.0 - math.cos(math.radians(45.0))) + lead_in
    slices.append(rounded_box_y(w - 2 * ins_end, eps, h - 2 * ins_end, corner_r - ins_end, 0.0, d - eps / 2.0, h / 2.0, seg=seg))

    return m3d.Manifold.hull(m3d.Manifold.batch_boolean(slices, m3d.OpType.Add))


def stadium_slot_x(dy, dz, thickness_x, cx, cy, cz):
    r = min(dy, dz) / 2.0
    if dz >= dy:
        c1 = cyl_x(r, thickness_x, cx, cy, cz + dz / 2.0 - r, seg=36)
        c2 = cyl_x(r, thickness_x, cx, cy, cz - dz / 2.0 + r, seg=36)
        return m3d.Manifold.hull(c1 + c2)
    else:
        c1 = cyl_x(r, thickness_x, cx, cy + dy / 2.0 - r, cz, seg=36)
        c2 = cyl_x(r, thickness_x, cx, cy - dy / 2.0 + r, cz, seg=36)
        return m3d.Manifold.hull(c1 + c2)


def stadium_slot_y(dx, dz, thickness_y, cx, cy, cz):
    r = min(dx, dz) / 2.0
    if dx >= dz:
        c1 = cyl_y(r, thickness_y, cx + dx / 2.0 - r, cy, cz, seg=36)
        c2 = cyl_y(r, thickness_y, cx - dx / 2.0 + r, cy, cz, seg=36)
        return m3d.Manifold.hull(c1 + c2)
    else:
        c1 = cyl_y(r, thickness_y, cx, cy, cz + dz / 2.0 - r, seg=36)
        c2 = cyl_y(r, thickness_y, cx, cy, cz - dz / 2.0 + r, seg=36)
        return m3d.Manifold.hull(c1 + c2)


def stadium_slot_z(dx, dy, thickness_z, cx=0.0, cy=0.0, cz=0.0):
    """Rounded pill cutout along Z axis."""
    r = min(dx, dy) / 2.0
    if dx >= dy:
        c1 = cyl_z(r, thickness_z, cx + dx / 2.0 - r, cy, cz, seg=32)
        c2 = cyl_z(r, thickness_z, cx - dx / 2.0 + r, cy, cz, seg=32)
        return m3d.Manifold.hull(c1 + c2)
    else:
        c1 = cyl_z(r, thickness_z, cx, cy + dy / 2.0 - r, cz, seg=32)
        c2 = cyl_z(r, thickness_z, cx, cy - dy / 2.0 + r, cz, seg=32)
        return m3d.Manifold.hull(c1 + c2)


def manifold_to_trimesh(man: m3d.Manifold) -> trimesh.Trimesh:
    mesh = man.to_mesh()
    verts = np.asarray(mesh.vert_properties[:, :3], dtype=np.float64)
    faces = np.asarray(mesh.tri_verts, dtype=np.int64)
    return trimesh.Trimesh(vertices=verts, faces=faces, process=False)


def export_stl(man: m3d.Manifold, filename: str, print_transform=None, require_single_body=True):
    m_out = print_transform(man) if print_transform else man
    n_parts = len(m_out.decompose())
    bb = m_out.bounding_box()
    m_out = m_out.translate([-(bb[0] + bb[3]) / 2.0, -(bb[1] + bb[4]) / 2.0, -bb[2]])
    tm = manifold_to_trimesh(m_out)
    path = os.path.join(OUT_DIR, filename)
    tm.export(path)
    nbb = m_out.bounding_box()
    dims = (nbb[3] - nbb[0], nbb[4] - nbb[1], nbb[5] - nbb[2])
    print(
        f"  [OK] {filename:<32s} | {dims[0]:6.1f} x {dims[1]:6.1f} x {dims[2]:6.1f} mm "
        f"| parts={n_parts} | watertight={tm.is_watertight} | vol={tm.volume/1000:.1f} cm3"
    )
    assert tm.is_watertight, f"{filename} is NOT watertight!"
    if require_single_body:
        assert n_parts == 1, f"{filename} has {n_parts} disconnected floating bodies!"
    return path, tm


# =============================================================================
# PART 1: INTEGRATED BACKPLATE + 4S1P BATTERY TRAY + HV BARRIER (01_wall_backplate.stl)
# =============================================================================
def build_wall_backplate():
    tol = 0.35
    pw = (W - 2 * WALL_SIDE) - 2 * tol          # 141.3 mm
    ph = (H - 2 * WALL_END) - 2 * tol           # 191.7 mm
    pr = max(1.0, CORNER_R - WALL_SIDE - tol)
    base = rounded_box_y(pw, BACK_T, ph, pr, 0.0, BACK_T / 2.0, H / 2.0, seg=48)

    parts = [base]

    # 1) 4x M3 Standoff Anchor Bosses (5 mm boss + 25 mm brass standoff = 30 mm -> PCB_Y_BACK = 33.0 mm)
    for (hx, hz) in PCB_HOLES:
        parts.append(cyl_y(4.5, 6.0, hx, BACK_T + 2.0, hz, seg=40))
        parts.append(cyl_y(6.0, 2.5, hx, BACK_T + 0.5, hz, seg=40))

    # 2) Integrated 4S1P 18650 Battery Tray (70.8 x 64.6 x 22.8 mm) on Left-Upper (+X)
    bat_cav_x = BAT_PACK_L + BAT_FIT_TOL      # 71.5 mm
    bat_cav_z = BAT_PACK_W + BAT_FIT_TOL      # 65.3 mm
    bat_wall_t = 2.6
    bat_wall_h = BAT_PACK_H + 1.0             # 23.8 mm (Y = 3.0..26.8, leaves 6.2 mm under PCB!)

    bat_outer = box(
        bat_cav_x + 2 * bat_wall_t,
        bat_wall_h + 0.5,
        bat_cav_z + 2 * bat_wall_t,
        BAT_CX,
        BACK_T + (bat_wall_h - 0.5) / 2.0,
        BAT_CZ,
    )
    parts.append(bat_outer)

    # 3) Rear 220VAC Cable Entry Boss & L-shaped HV Isolation Barrier enclosing actual 220V zone (Z=46..82, X<-24)
    parts.append(box(18.0, 4.0, 20.0, AC_X, BACK_T + 1.5, AC_Z))
    # Vertical HV barrier at X=-26.0 (Z=46..82) + Horizontal HV barrier at Z=81.2 (X=-67..-24.8), embedded 0.5 mm into base
    parts.append(box(2.4, 22.5, 36.0, -26.0, BACK_T + 10.75, 64.0))
    parts.append(box(42.2, 22.5, 2.4, -45.9, BACK_T + 10.75, 81.2))

    # 4) 4x Side-lock mounting flanges
    flange_d = 11.5
    flange_t = 4.2
    flange_h = 16.0
    for sx in [-1, 1]:
        fx = sx * (pw / 2.0 - flange_t / 2.0 - 0.1)
        for sz in SIDE_SCREW_ZS:
            parts.append(box(flange_t, flange_d + 1.0, flange_h, fx, BACK_T + (flange_d - 1.0) / 2.0, sz))

    # 5) Top/Bottom stiffening ribs
    parts.append(box(pw - 36.0, 3.0, 2.5, 0.0, BACK_T + 1.0, 22.0))
    parts.append(box(pw - 36.0, 3.0, 2.5, 0.0, BACK_T + 1.0, 176.0))

    solid = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)

    cuts = []
    # Carve battery pocket strictly above BACK_T (Y = 3.0..27.8) so baseplate floor stays solid
    bat_pocket = box(bat_cav_x, bat_wall_h + 1.0, bat_cav_z, BAT_CX, BACK_T + bat_wall_h / 2.0 + 0.5, BAT_CZ)
    cuts.append(bat_pocket)

    # Full-depth bottom wire exit channel (24 mm wide, X in [24..48], directly above J10 @ X=+46.5, Z=52.5)
    # Leaves sturdy 8.35 mm bottom-left corner stop (+48.0..+56.35) so battery cannot slip downward!
    wire_slot_z = BAT_CZ - bat_cav_z / 2.0 - bat_wall_t / 2.0
    cuts.append(
        box(24.0, bat_wall_h + 2.0, bat_wall_t + 3.0, 36.0, BACK_T + (bat_wall_h + 2.0) / 2.0, wire_slot_z)
    )

    # 1) PCB M3 standoff pilot bores (Ø2.80 mm)
    for (hx, hz) in PCB_HOLES:
        cuts.append(cyl_y(1.40, 10.0, hx, BACK_T + 2.5, hz, seg=32))

    # 2) 4x Side-lock M3 holes (Ø2.80 mm)
    for sx in [-1, 1]:
        for sz in SIDE_SCREW_ZS:
            cuts.append(cyl_x(1.40, 14.0, sx * (pw / 2.0 - 2.0), SIDE_SCREW_Y, sz, seg=32))

    # 3) 2x Keyhole wall-mount slots
    for kz in [176.0, 22.0]:
        cuts.append(cyl_y(4.6, 12.0, 0.0, BACK_T / 2.0, kz - 4.5, seg=36))
        cuts.append(stadium_slot_y(4.6, 12.0, 12.0, 0.0, BACK_T / 2.0, kz + 0.5))

    # 4) Rear 220VAC cable entry hole (Ø10.5 mm) at (AC_X=-59.5, AC_Z=69.0) aligned to J1
    cuts.append(cyl_y(5.25, 14.0, AC_X, BACK_T / 2.0, AC_Z, seg=40))

    # 5) Hidden rear ventilation slots
    for vx in [-35.0, -25.0, -15.0, 15.0, 25.0, 35.0]:
        cuts.append(stadium_slot_y(4.0, 12.0, 12.0, vx, BACK_T / 2.0, 166.0))
        cuts.append(stadium_slot_y(4.0, 12.0, 12.0, vx, BACK_T / 2.0, 32.0))

    return solid - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)


# =============================================================================
# PART 2: MAIN ARCHITECTURAL LAMP SHELL (02_main_lamp_shell.stl)
# =============================================================================
def build_main_lamp_shell():
    outer = rounded_outer_body(W, D, H, CORNER_R, front_bevel=FRONT_BEVEL, rear_chamfer=REAR_CHAMFER, seg=48)

    inner_w = W - 2 * WALL_SIDE
    inner_d = D - WALL_FRONT
    inner_h = H - 2 * WALL_END
    inner_r = max(1.0, CORNER_R - WALL_SIDE)
    cavity = rounded_box_y(inner_w, inner_d + 2.0, inner_h, inner_r, 0.0, (inner_d - 2.0) / 2.0, H / 2.0, seg=48)
    shell = outer - cavity

    adds = [shell]

    # 1) 4x Top & 4x Bottom M3 bosses for LED Ring Holders (OD=86.0 mm, ID=72.0 mm)
    for z_base, z_dir in [(WALL_END, 1), (H - WALL_END, -1)]:
        for bx in [-LED_EAR_OFF, LED_EAR_OFF]:
            for by in [RING_Y - LED_EAR_OFF, RING_Y + LED_EAR_OFF]:
                boss = cyl_z(4.0, BOSS_TIP + 1.0, bx, by, z_base + z_dir * (BOSS_TIP - 1.0) / 2.0, seg=32)
                adds.append(boss)
                if by > RING_Y:
                    hb = 15.5   # wall-end height 15.5 mm (Z<=17.5) so the big touch pocket (Z>=19) stays clear
                    gusset = m3d.Manifold.hull(
                        cyl_z(3.0, BOSS_TIP + 0.8, bx, by, z_base + z_dir * (BOSS_TIP - 0.8) / 2.0, seg=24)
                        + box(6.0, 2.0, hb, bx, D - WALL_FRONT + 0.2, z_base + z_dir * (hb / 2.0 - 0.8))
                    )
                else:
                    sx_out = 1.0 if bx > 0 else -1.0
                    gusset = m3d.Manifold.hull(
                        cyl_z(2.6, BOSS_TIP + 0.8, bx, by + 1.4, z_base + z_dir * (BOSS_TIP - 0.8) / 2.0, seg=24)
                        + box(5.2, 2.0, 1.6, bx + sx_out * 7.0, by + 11.5, z_base - z_dir * 0.2)
                    )
                adds.append(gusset)
                if by < RING_Y and LED_TILT_DEG > 0:
                    xf0, xf1 = LED_EAR_OFF, W / 2.0 - WALL_SIDE + 1.0
                    adds.append(box(xf1 - xf0, 2.5, BOSS_TIP + 0.8, (1.0 if bx > 0 else -1.0) * (xf0 + xf1) / 2.0,
                                    by + 0.5, z_base + z_dir * (BOSS_TIP - 0.8) / 2.0))

    # 2) 4x Internal M3 bosses on front wall inner face for Sensor Tilt Cradle
    for bx in SENSOR_BOSS_XS:
        for bz in SENSOR_BOSS_ZS:
            adds.append(cyl_y(3.8, 8.0, bx, D - WALL_FRONT - 3.0, bz, seg=32))

    # 3) PIR AM312 stepped retention collar (OD 16.2 mm -> inner bore Ø12.6 mm seats Ø12.0 mm lens flange flush!)
    adds.append(cyl_y(8.1, 6.5, 0.0, D - WALL_FRONT - 2.25, 150.0, seg=48))

    # 4) 4x Corner rear stop tabs
    for sx in [-55.0, 55.0]:
        for z_base, z_dir in [(WALL_END, 1), (H - WALL_END, -1)]:
            tab = m3d.Manifold.hull(
                box(16.0, 2.2, 3.4, sx, BACK_T + 1.1, z_base + z_dir * 0.7)
                + box(16.0, 2.2, 1.0, sx, BACK_T + 4.5, z_base - z_dir * 0.3)
            )
            adds.append(tab)

    shell = m3d.Manifold.batch_boolean(adds, m3d.OpType.Add)

    cuts = []
    # Top & Bottom circular light apertures (Ø88.5 mm)
    cuts.append(cyl_z(APERTURE_D / 2.0, 12.0, 0.0, RING_Y, 0.0, seg=96))
    cuts.append(cyl_z(APERTURE_D / 2.0, 12.0, 0.0, RING_Y, H, seg=96))

    for z_base, z_dir in [(WALL_END, 1), (H - WALL_END, -1)]:
        for bx in [-LED_EAR_OFF, LED_EAR_OFF]:
            for by in [RING_Y - LED_EAR_OFF, RING_Y + LED_EAR_OFF]:
                cuts.append(cyl_z(1.40, 11.0, bx, by, z_base + z_dir * (BOSS_TIP - 3.7), seg=28))

    for bx in SENSOR_BOSS_XS:
        for bz in SENSOR_BOSS_ZS:
            cuts.append(cyl_y(1.40, 8.0, bx, D - WALL_FRONT - 4.5, bz, seg=28))

    for sx in [-1, 1]:
        for sz in SIDE_SCREW_ZS:
            cuts.append(cyl_x(1.7, 10.0, sx * (W / 2.0 - 1.5), SIDE_SCREW_Y, sz, seg=28))
            cuts.append(cyl_x(3.1, 1.6, sx * (W / 2.0 - 0.7), SIDE_SCREW_Y, sz, seg=28))

    # USB-C flashing port on LEFT wall (+X) aligned to J2 (USB_Y = 36.2 mm)
    cuts.append(stadium_slot_x(9.0, 15.0, 10.0, W / 2.0 - 1.5, USB_Y, USB_Z))

    # Front Sensor Features:
    # 7a) PIR AM312 2-step bore: Ø10.4 mm through outer front wall + Ø12.6 mm inner seat for Ø12.0 mm lens rim
    cuts.append(cyl_y(PIR_DOME_D / 2.0, 16.0, 0.0, D - 3.0, 150.0, seg=48))
    cuts.append(cyl_y(PIR_FLANGE_D / 2.0, 10.0, 0.0, D - WALL_FRONT - 5.0, 150.0, seg=48))

    # 7b) ToF optical window (12.0 x 9.5 mm angled 20 deg down -> clears FoV without optical crosstalk)
    tof_beam = box(12.0, 16.0, 9.5).rotate([-20.0, 0.0, 0.0]).translate([0.0, D - 1.2, 122.0])
    cuts.append(tof_beam)

    # 7c) HLK-LD2410C stealth pocket (thins front wall internally from 2.4 -> 1.6 mm)
    cuts.append(box(RAD_W + 2.0, 1.0, RAD_H + 2.0, 0.0, D - 1.6 - 0.5, 85.0))

    # 7d) Accessible extra-large pill touch zone (112 x 40 mm @ 1.2 mm thin inner pocket)
    #     Stick ~108 x 36 mm copper foil tape inside connected to the small red TTP223 pad!
    cuts.append(stadium_slot_y(TOUCH_POCKET_W, TOUCH_POCKET_H, 2.4, 0.0, D - 1.2 - 1.2, TOUCH_Z))
    #     Large 106 x 34 mm tactile debossed pill ring (0.4 mm deep, 1.8 mm stroke) on outer front face
    touch_pill_outer = stadium_slot_y(TOUCH_OUTER_W, TOUCH_OUTER_H, 0.8, 0.0, D, TOUCH_Z)
    touch_pill_inner = stadium_slot_y(TOUCH_OUTER_W - 3.6, TOUCH_OUTER_H - 3.6, 1.6, 0.0, D, TOUCH_Z)
    cuts.append(touch_pill_outer - touch_pill_inner)

    # Buzzer acoustic louver grille on LEFT wall (+X) aligned to J9 (BUZZER_Z / BUZZER_Y)
    for i in range(4):
        cuts.append(stadium_slot_x(16.0, 1.8, 10.0, W / 2.0 - 1.5, BUZZER_Y, BUZZER_Z + (i - 1.5) * 4.2))

    # Thermal convection slots on RIGHT side wall (-X) near HLK-20M05
    for i in range(6):
        cuts.append(stadium_slot_x(2.2, 14.0, 10.0, -W / 2.0 + 1.5, 36.0 + i * 4.2, 72.0))

    return shell - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)


# =============================================================================
# PART 3: 24-LED RGB RING HOLDER + SOLID CENTER + WIRE SLOTS (03_led_ring_holder_x2.stl)
# =============================================================================
def _plane_cube(z0, tilt_deg, above):
    """Big cube whose one face is the plane z = z0 - y*tan(tilt) (cube lies above it if above=True, else below)."""
    S = 600.0
    c = m3d.Manifold.cube([S, S, S], center=True).rotate([-tilt_deg, 0.0, 0.0])
    off = S / (2.0 * math.cos(math.radians(tilt_deg)))
    return c.translate([0.0, 0.0, z0 + off if above else z0 - off])


def build_led_ring_holder_tilted():
    H_h = float(HOLDER_H)
    body = cyl_z(45.2, H_h, 0.0, 0.0, H_h / 2.0, seg=96)
    ears = []
    for ex in [-LED_EAR_OFF, LED_EAR_OFF]:
        for ey in [-LED_EAR_OFF, LED_EAR_OFF]:
            ears.append(m3d.Manifold.hull(
                cyl_z(4.6, HOLDER_EAR_T, ex, ey, H_h - HOLDER_EAR_T / 2.0, seg=32) +
                cyl_z(4.6, HOLDER_EAR_T, ex * 0.72, ey * 0.72, H_h - HOLDER_EAR_T / 2.0, seg=32)))
    solid = m3d.Manifold.batch_boolean([body] + ears, m3d.OpType.Add)

    cuts = []
    well = cyl_z(R_WELL, H_h + 2.0, 0.0, 0.0, H_h / 2.0, seg=96) ^ _plane_cube(HOLDER_ZF0, LED_TILT_DEG, above=False)
    cuts.append(well)
    for ex in [-LED_EAR_OFF, LED_EAR_OFF]:
        for ey in [-LED_EAR_OFF, LED_EAR_OFF]:
            cuts.append(cyl_z(1.7, 10.0, ex, ey, H_h - HOLDER_EAR_T / 2.0, seg=28))
    # 4x post-solder wire slots centered under the tilted ring channel (X-axis @ 39.5 mm, Y-axis @ 38.2 mm)
    cuts.append(stadium_slot_z(6.2, 15.0, H_h + 1.0,  39.5,   0.0, H_h / 2.0 + 0.5))
    cuts.append(stadium_slot_z(6.2, 15.0, H_h + 1.0, -39.5,   0.0, H_h / 2.0 + 0.5))
    cuts.append(stadium_slot_z(15.0, 6.2, H_h + 1.0,   0.0,  38.2, H_h / 2.0 + 0.5))
    cuts.append(stadium_slot_z(15.0, 6.2, H_h + 1.0,   0.0, -38.2, H_h / 2.0 + 0.5))
    res = solid - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)
    # Solid center island (blocks light bleed through ring ID), tilted with seat
    island = cyl_z(RGB_ID / 2.0 - 0.8, 3.0, 0.0, 0.0, -1.0).rotate([-LED_TILT_DEG, 0.0, 0.0]).translate([0.0, 0.0, HOLDER_ZF0])
    return res + island


def build_ring_in_holder_frame():
    """Reference WS2812B ring seated on the tilted face (holder-local frame, front side = -z)."""
    ring = cyl_z(RGB_OD / 2.0, 3.2, 0.0, 0.0, -1.6) - cyl_z(RGB_ID / 2.0, 4.0, 0.0, 0.0, -1.6)
    return ring.rotate([-LED_TILT_DEG, 0.0, 0.0]).translate([0.0, 0.0, HOLDER_ZF0])


def build_led_ring_holder():
    if LED_TILT_DEG > 0:
        return build_led_ring_holder_tilted()
    outer_r = 45.2
    pocket_outer_r = RGB_OD / 2.0 + RGB_TOL
    pocket_inner_r = RGB_ID / 2.0 - 0.80
    plenum_h = 10.5
    floor_t = 2.6
    total_h = plenum_h + floor_t

    body = cyl_z(outer_r, total_h, 0.0, 0.0, total_h / 2.0, seg=96)

    ears = []
    for ex in [-LED_EAR_OFF, LED_EAR_OFF]:
        for ey in [-LED_EAR_OFF, LED_EAR_OFF]:
            ear = m3d.Manifold.hull(
                cyl_z(4.6, 3.0, ex, ey, total_h - 1.5, seg=32) +
                cyl_z(4.6, 3.0, ex * 0.72, ey * 0.72, total_h - 1.5, seg=32)
            )
            ears.append(ear)
    solid = m3d.Manifold.batch_boolean([body] + ears, m3d.OpType.Add)

    cuts = []
    cuts.append(cyl_z(pocket_outer_r, plenum_h + 1.0, 0.0, 0.0, plenum_h / 2.0 - 0.5, seg=96))
    for ex in [-LED_EAR_OFF, LED_EAR_OFF]:
        for ey in [-LED_EAR_OFF, LED_EAR_OFF]:
            cuts.append(cyl_z(1.7, 10.0, ex, ey, total_h - 1.5, seg=28))
    for deg in [0, 90, 180, 270]:
        slot = stadium_slot_z(6.2, 15.0, floor_t + 4.0, 39.5, 0.0, plenum_h + floor_t / 2.0).rotate([0.0, 0.0, deg])
        cuts.append(slot)

    res = solid - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)
    center_disc = cyl_z(pocket_inner_r, 3.7, 0.0, 0.0, plenum_h - 1.35, seg=96)
    return res + center_disc


# =============================================================================
# PART 4: WALL-WASHER LIGHT DIFFUSER DISC (04_diffuser_disc_x2.stl)
# =============================================================================
def build_diffuser_disc(style=DIFFUSER_STYLE):
    r_flange = 45.0
    r_out    = APERTURE_D / 2.0 - 0.45
    r_in     = 40.5

    if style == "flat":
        flange_f = cyl_z(r_flange, 1.1, 0.0, 0.0, 0.55, seg=96)
        base_f = cyl_z(r_out, 3.2, 0.0, 0.0, 1.60, seg=96)
        if not USE_MASK:
            return flange_f + base_f          # plain 3.2 mm disc, no recess
        recess_f = cyl_z(r_in, 2.0, 0.0, 0.0, 3.4, seg=96)
        return (flange_f + base_f) - recess_f

    flange = cyl_z(r_flange, 1.1, 0.0, 0.0, 0.55, seg=96)
    base   = cyl_z(r_out, 3.2, 0.0, 0.0, 1.60, seg=96)
    wedge_ang = math.degrees(math.atan2(2.4 - 0.8, 2.0 * r_in))
    recess_cut = (
        box(100.0, 100.0, 10.0, 0.0, 0.0, 5.0)
        .rotate([wedge_ang, 0.0, 0.0])
        .translate([0.0, 0.0, 1.6])
    ) ^ cyl_z(r_in, 20.0, 0.0, 0.0, 5.0, seg=96)
    disc = (flange + base) - recess_cut

    if style == "louver":
        fins = []
        for fy in [-24.0, -14.0, -4.0, 6.0, 16.0, 26.0]:
            fin = box(90.0, 1.3, 10.5).rotate([45.0, 0.0, 0.0]).translate([0.0, fy, 4.0])
            fins.append(fin)
        front_lip = (
            (cyl_z(r_out, 7.5, 0.0, 0.0, 3.75, seg=96) - cyl_z(r_in, 8.5, 0.0, 0.0, 3.75, seg=96))
            ^ box(100.0, 30.0, 10.0, 0.0, 33.0, 3.75)
        )
        louver_assy = m3d.Manifold.batch_boolean(fins + [front_lip], m3d.OpType.Add)
        louver_clipped = louver_assy ^ cyl_z(r_out, 7.5, 0.0, 0.0, 3.75, seg=96)
        return disc + louver_clipped

    elif style == "scoop":
        outer_hood = m3d.Manifold.hull(
            cyl_z(r_out, 0.4, 0.0, 0.0, 3.0, seg=96) +
            cyl_z(36.0,  0.4, 0.0, -6.0, 17.0, seg=96)
        )
        inner_hood = m3d.Manifold.hull(
            cyl_z(r_out - 2.6, 0.4, 0.0, 0.0, 2.8, seg=96) +
            cyl_z(33.4,        0.4, 0.0, -6.0, 17.4, seg=96)
        )
        hood_shell = outer_hood - inner_hood
        diag_cut = (
            box(120.0, 140.0, 40.0, 0.0, 0.0, 20.0)
            .rotate([20.0, 0.0, 0.0])
            .translate([0.0, 0.0, 9.5])
        ) ^ box(120.0, 140.0, 60.0, 0.0, 0.0, 33.2)
        hood = hood_shell - diag_cut
        return disc + hood

    return disc


def build_diffuser_mask():
    """04b: opaque D-shaped mask (print in BLACK, 0.8 mm) glued into diffuser recess on ROOM side (+Y)."""
    r_in = 40.5
    disc = cyl_z(r_in - 0.2, 0.8, 0.0, 0.0, 2.8, seg=96)
    half = box(100.0, 60.0, 2.0, 0.0, MASK_EDGE_Y + 30.0, 2.8)
    return disc ^ half


# =============================================================================
# PART 5: 2-SENSOR TILT CRADLE + WIDE TOUCH BACKING BRIDGE (05_sensor_tilt_cradle.stl)
# - Solid 20-deg wedges grounded flat to print bed Y=100.0 (ZERO overhang, ZERO support!)
# - Holds ONLY 2 tilted modules:
#   1) VL53L0/1XV2 (preset TOF_VARIANT) with bottom-aligned 6-pin rear pass-through
#   2) HLK-LD2410C (22.6 x 16.5 mm pocket) with bottom-aligned 5-pin rear pass-through
# - Wide bottom backing bridge (46 x 20 mm) supports the 55x28 mm copper foil tape &
#   clamps the small red TTP223 (15x11 mm) cleanly in the center with SMD relief + wire slot.
# =============================================================================
def build_sensor_tilt_cradle():
    y_flange = D - WALL_FRONT - 7.0  # 102.6 mm (mates flush with front M3 boss tips)
    flange_t = 2.6
    y_back = y_flange - flange_t     # 100.0 mm (flat 3D print bed)

    # 1) Solid upper mounting frame for the 2 tilted sensors (VL53L0/1XV2 + HLK-LD2410C)
    frame = box(52.0, flange_t, 82.0, 0.0, y_flange - flange_t / 2.0, 100.0)

    def make_tilted_wedge_pocket(w_in, h_in, y_seat, z_center, pin_cut_w, pin_cut_h, pin_dz=0.0):
        """Solid 20-deg wedge grounded flat to print bed (0 overhang) + rear pin/wire pass-through."""
        wall = 2.0
        lip_d = 3.6
        wedge_back = box(w_in + 2 * wall, 12.0, h_in + 2 * wall, 0.0, -6.0, 0.0)
        rim_outer = box(w_in + 2 * wall, lip_d, h_in + 2 * wall, 0.0, lip_d / 2.0, 0.0)
        rim_pocket = box(w_in, lip_d + 2.0, h_in, 0.0, lip_d / 2.0 + 0.5, 0.0)
        body = (wedge_back + (rim_outer - rim_pocket)).rotate([-20.0, 0.0, 0.0]).translate([0.0, y_seat, z_center])
        pin_cut = (
            box(pin_cut_w, 24.0, pin_cut_h, 0.0, -9.0, pin_dz)
            .rotate([-20.0, 0.0, 0.0])
            .translate([0.0, y_seat, z_center])
        )
        return body, pin_cut

    # 2) ToF VL53L0/1XV2 (25.5 x 11.2 mm pocket, bottom-aligned 17.4 x 8.8 mm 6-pin rear window)
    tof_body, tof_cut = make_tilted_wedge_pocket(TOF_W, TOF_H, 103.8, 124.5, TOF_PIN_W, TOF_PIN_H, TOF_PIN_DZ)

    # 3) Radar HLK-LD2410C (22.6 x 16.5 mm pocket, bottom-aligned 17.6 x 14.2 mm 5-pin rear window)
    rad_body, rad_cut = make_tilted_wedge_pocket(RAD_W, RAD_H, 103.8, 84.5, RAD_PIN_W, RAD_PIN_H, RAD_PIN_DZ)

    # 4) Wide Backing Bridge for the 112x40 mm Accessible Touch Zone (copper tape + small red TTP223)
    #    Spans X in [-26, +26], Z in [29, 60] (clears bottom LED bosses at X=+-36 & led_bot at Y<=97.2!)
    touch_bridge = box(52.0, flange_t, 31.0, 0.0, y_flange - flange_t / 2.0, 44.5)   # Z in [29, 60]
    #    Wide backing pad (80 x 20 mm) reaches Y=108.1 (backs the ~108x36 mm copper tape; add 1-1.5 mm foam if you want it to press)
    wide_y_tip = (D - 1.2) - 2.7          # 108.1 mm
    wide_h_y = wide_y_tip - y_back        # 8.1 mm
    touch_wide_pad = box(80.0, wide_h_y, 20.0, 0.0, y_back + wide_h_y / 2.0, TOUCH_Z)   # 80 x 20 mm backing pad
    #    Center U-clamp rails (11.6 x 10.0 mm) reach Y=109.0 (clamps 1.6 mm TTP223 PCB + 0.1 mm tape flush)
    clamp_y_tip = (D - 1.2) - 1.8         # 109.0 mm (0.6 mm clear of main inner shell wall Y=109.6)
    clamp_h_y = clamp_y_tip - y_back      # 9.0 mm
    touch_center_clamp = box(11.6, clamp_h_y, 10.0, 0.0, y_back + clamp_h_y / 2.0, TOUCH_Z + 2.5)
    #    Center SMD relief pocket (clears U1/LED1 on back of TTP223) + bottom wire exit channel
    smd_cavity = box(7.6, 2.4, 8.8, 0.0, clamp_y_tip - 1.0, TOUCH_Z + 1.4)
    wire_notch = box(12.0, clamp_y_tip - y_flange + 1.0, 9.5, 0.0, (y_flange + clamp_y_tip) / 2.0 + 0.5, TOUCH_Z - 6.25)
    touch_assy = (touch_bridge + touch_wide_pad + touch_center_clamp) - smd_cavity - wire_notch

    solid = m3d.Manifold.batch_boolean([frame, tof_body, rad_body, touch_assy], m3d.OpType.Add)

    cuts = [tof_cut, rad_cut]
    for bx in SENSOR_BOSS_XS:
        for bz in SENSOR_BOSS_ZS:
            cuts.append(cyl_y(1.7, 12.0, bx, y_flange, bz, seg=28))
    cuts.append(box(120.0, 30.0, 160.0, 0.0, D - WALL_FRONT + 15.0, 95.0))
    cuts.append(box(120.0, 30.0, 160.0, 0.0, y_back - 15.0, 95.0))
    return solid - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)


# =============================================================================
# REFERENCE VISUALIZATION DUMMIES FOR PREVIEW
# =============================================================================
def build_reference_dummies():
    pcb = box(PCB_W, PCB_T, PCB_H, 0.0, PCB_Y_BACK + PCB_T / 2.0, (PCB_Z_TOP + PCB_Z_BOT) / 2.0)
    hlk = box(60.0, 24.0, 36.0, -11.5, PCB_Y_BACK + PCB_T + 12.0, 64.5)
    esp = box(18.0, 3.5, 25.5, 20.0, PCB_Y_BACK + PCB_T + 1.75, 139.5)
    so_len = STANDOFF_H - 5.0 - 0.2
    standoffs = [cyl_y(2.5, so_len, hx, BACK_T + 5.1 + so_len / 2.0, hz, seg=6) for (hx, hz) in PCB_HOLES]
    pcb_assy = m3d.Manifold.batch_boolean([pcb, hlk, esp] + standoffs, m3d.OpType.Add)

    if LED_TILT_DEG > 0:
        ring_loc = build_ring_in_holder_frame()
        ring_bot = ring_loc.translate([0.0, RING_Y, WALL_END + 1.3])
        ring_top = ring_loc.rotate([0.0, 180.0, 0.0]).translate([0.0, RING_Y, H - WALL_END - 1.3])
    else:
        ring_shape = cyl_z(RGB_OD / 2.0, 3.2, 0.0, RING_Y, 0.0, seg=96) - cyl_z(RGB_ID / 2.0, 4.0, 0.0, RING_Y, 0.0, seg=96)
        ring_bot = ring_shape.translate([0.0, 0.0, WALL_END + 1.3 + 10.5 - 1.7])
        ring_top = ring_shape.translate([0.0, 0.0, H - WALL_END - 1.3 - 10.5 + 1.7])

    bat_pack = box(BAT_PACK_L, BAT_PACK_H, BAT_PACK_W, BAT_CX, BACK_T + BAT_PACK_H / 2.0 + 0.2, BAT_CZ)
    return pcb_assy, ring_bot + ring_top, bat_pack


# =============================================================================
# MATPLOTLIB 3D SHADED ENGINEERING PREVIEW RENDERER
# =============================================================================
def render_scene(meshes_colors, out_png, elev=22, azim=52, title=""):
    fig = plt.figure(figsize=(10, 8), dpi=160, facecolor="#F5F7FA")
    ax = fig.add_subplot(111, projection="3d", facecolor="#F5F7FA")
    light1 = np.array([0.45, 0.65, 0.60]); light1 /= np.linalg.norm(light1)
    light2 = np.array([-0.55, -0.45, 0.70]); light2 /= np.linalg.norm(light2)

    all_pts = []
    for tm, rgb, alpha in meshes_colors:
        v = tm.vertices
        f = tm.faces
        all_pts.append(v)
        tris = v[f]
        e1 = tris[:, 1] - tris[:, 0]
        e2 = tris[:, 2] - tris[:, 0]
        norms = np.cross(e1, e2)
        nlen = np.linalg.norm(norms, axis=1, keepdims=True) + 1e-12
        norms /= nlen
        diff = 0.65 * np.clip(np.dot(norms, light1), 0.0, 1.0) + 0.35 * np.clip(np.dot(norms, light2), 0.0, 1.0)
        shade = 0.42 + 0.58 * diff
        base = np.array(rgb, dtype=np.float64)
        face_cols = np.empty((len(f), 4), dtype=np.float64)
        face_cols[:, :3] = np.clip(base[None, :] * shade[:, None], 0.0, 1.0)
        face_cols[:, 3] = alpha

        poly = Poly3DCollection(tris, facecolors=face_cols, edgecolors="none", linewidths=0.0)
        ax.add_collection3d(poly)

    pts = np.vstack(all_pts)
    mins, maxs = pts.min(axis=0), pts.max(axis=0)
    center = (mins + maxs) / 2.0
    span = float(np.max(maxs - mins)) * 0.54
    ax.set_xlim(center[0] - span, center[0] + span)
    ax.set_ylim(center[1] - span, center[1] + span)
    ax.set_zlim(center[2] - span, center[2] + span)
    ax.view_init(elev=elev, azim=azim)
    ax.set_box_aspect([1, 1, 1])
    ax.set_axis_off()
    ax.set_title(title, fontsize=13, fontweight="bold", color="#1E293B", pad=8)
    plt.tight_layout()
    plt.savefig(out_png, dpi=160, bbox_inches="tight", facecolor="#F5F7FA")
    plt.close(fig)
    print(f"  [RENDER] {os.path.basename(out_png)}")


def main():
    print(f"=== BUILDING HEARTH ENCLOSURE (ToF='{TOF_VARIANT}', Radar='{RADAR_VARIANT}', diffuser='{DIFFUSER_STYLE}') -> {OUT_DIR} ===")
    backplate = build_wall_backplate()
    shell = build_main_lamp_shell()
    led_holder_local = build_led_ring_holder()
    diffuser_local = build_diffuser_disc(DIFFUSER_STYLE)
    sensor_cradle = build_sensor_tilt_cradle()
    mask_local = build_diffuser_mask() if (DIFFUSER_STYLE == "flat" and USE_MASK) else None

    dif_bot = diffuser_local.rotate([0.0, 180.0, 0.0]).translate([0.0, RING_Y, WALL_END + 1.2])
    led_bot = led_holder_local.translate([0.0, RING_Y, WALL_END + 1.3])
    dif_top = diffuser_local.translate([0.0, RING_Y, H - WALL_END - 1.2])
    led_top = led_holder_local.rotate([0.0, 180.0, 0.0]).translate([0.0, RING_Y, H - WALL_END - 1.3])

    print("\n=== EXPORTING PRINT-READY WATERTIGHT STL FILES (UPRIGHT & NON-MIRRORED) ===")
    export_stl(backplate, "01_wall_backplate.stl", lambda m: m.rotate([90.0, 0.0, 0.0]).rotate([0.0, 0.0, 180.0]))
    export_stl(shell, "02_main_lamp_shell.stl", lambda m: m.rotate([-90.0, 0.0, 0.0]))
    export_stl(led_holder_local, "03_led_ring_holder_x2.stl", lambda m: m.rotate([180.0, 0.0, 0.0]))
    export_stl(diffuser_local, "04_diffuser_disc_x2.stl")
    if mask_local is not None:
        export_stl(mask_local, "04b_diffuser_mask_x2_BLACK.stl")
    export_stl(sensor_cradle, "05_sensor_tilt_cradle.stl", lambda m: m.rotate([90.0, 0.0, 0.0]).rotate([0.0, 0.0, 180.0]))

    full_assy = m3d.Manifold.batch_boolean(
        [backplate, shell, led_bot, led_top, dif_bot, dif_top, sensor_cradle]
        + ([mask_local.rotate([0.0, 180.0, 0.0]).translate([0.0, RING_Y, WALL_END + 1.2]),
            mask_local.translate([0.0, RING_Y, H - WALL_END - 1.2])] if mask_local is not None else []),
        m3d.OpType.Add,
    )
    export_stl(full_assy, "00_full_assembly_preview.stl", require_single_body=False)

    pcb_d, rings_d, bat_d = build_reference_dummies()

    print("\n=== 3D BOOLEAN COLLISION VERIFICATION (ALL 10 SOLIDS) ===")
    named = [
        ("backplate+bat_tray", backplate), ("shell", shell), ("led_bot", led_bot), ("led_top", led_top),
        ("dif_bot", dif_bot), ("dif_top", dif_top), ("sensor_cradle", sensor_cradle),
        ("pcb+standoffs+hlk+esp", pcb_d), ("rgb_rings", rings_d), ("cells_4s", bat_d),
    ]
    collisions = 0
    for i in range(len(named)):
        for j in range(i + 1, len(named)):
            ov = named[i][1] ^ named[j][1]
            vol = ov.volume()
            if vol > 0.5:
                bb = ov.bounding_box()
                print(
                    f"  [COLLISION!] {named[i][0]} <-> {named[j][0]}: {vol:.2f} mm3 | "
                    f"X:[{bb[0]:.1f},{bb[3]:.1f}] Y:[{bb[1]:.1f},{bb[4]:.1f}] Z:[{bb[2]:.1f},{bb[5]:.1f}]"
                )
                collisions += 1
    print(f"  Total collisions: {collisions}")
    assert collisions == 0, f"Found {collisions} 3D collisions!"

    print("\n=== GENERATING 3D ENGINEERING PREVIEW RENDERS ===")
    tm_shell = manifold_to_trimesh(shell)
    tm_back = manifold_to_trimesh(backplate)
    tm_led_b = manifold_to_trimesh(led_bot)
    tm_led_t = manifold_to_trimesh(led_top)
    tm_dif_b = manifold_to_trimesh(dif_bot)
    tm_dif_t = manifold_to_trimesh(dif_top)
    tm_sens = manifold_to_trimesh(sensor_cradle)
    tm_pcb = manifold_to_trimesh(pcb_d)
    tm_rings = manifold_to_trimesh(rings_d)
    tm_cells = manifold_to_trimesh(bat_d)

    C_SHELL = (0.34, 0.37, 0.42)
    C_BACK  = (0.45, 0.50, 0.56)
    C_DIF   = (0.96, 0.97, 0.99)
    C_HOLD  = (0.25, 0.48, 0.78)
    C_SENS  = (0.88, 0.48, 0.16)
    C_PCB   = (0.14, 0.54, 0.28)
    C_RING  = (0.96, 0.78, 0.16)
    C_CELL  = (0.16, 0.68, 0.78)

    render_scene(
        [(tm_shell, C_SHELL, 1.0), (tm_back, C_BACK, 1.0), (tm_dif_t, C_DIF, 1.0), (tm_dif_b, C_DIF, 1.0)],
        os.path.join(OUT_DIR, "preview_01_exterior_iso.png"),
        elev=20, azim=52,
        title=f"Hearth Wall Sconce ({DIFFUSER_STYLE} diffusers + {TOUCH_OUTER_W:.0f}x{TOUCH_OUTER_H:.0f}mm Touch) - Front-Left Iso"
    )
    render_scene(
        [(tm_shell, C_SHELL, 1.0), (tm_back, C_BACK, 1.0), (tm_dif_b, C_DIF, 1.0), (tm_led_b, C_HOLD, 1.0)],
        os.path.join(OUT_DIR, "preview_02_bottom_detail.png"),
        elev=-24, azim=48,
        title="Bottom Diffuser + Large Pill Touch + Left USB-C & Buzzer Vents"
    )
    render_scene(
        [
            (tm_back, C_BACK, 0.95),
            (tm_cells, C_CELL, 1.0),
            (tm_pcb, C_PCB, 0.90),
            (tm_rings, C_RING, 1.0),
            (tm_led_t, C_HOLD, 0.85),
            (tm_led_b, C_HOLD, 0.85),
            (tm_sens, C_SENS, 0.95),
            (tm_shell, C_SHELL, 0.16),
        ],
        os.path.join(OUT_DIR, "preview_03_internal_xray.png"),
        elev=18, azim=135,
        title=f"Internal Fitment: {TOF_VARIANT} + {RADAR_VARIANT} + Wide Touch Bridge + 4S Tray"
    )
    render_scene(
        [
            (manifold_to_trimesh(backplate.translate([0, -75, 0])), C_BACK, 1.0),
            (manifold_to_trimesh(bat_d.translate([0, -45, 0])), C_CELL, 1.0),
            (manifold_to_trimesh(pcb_d.translate([0, -15, 0])), C_PCB, 1.0),
            (manifold_to_trimesh(shell.translate([0, 45, 0])), C_SHELL, 0.88),
            (manifold_to_trimesh(sensor_cradle.translate([0, 120, 0])), C_SENS, 1.0),
            (manifold_to_trimesh(led_top.translate([0, 45, 45])), C_HOLD, 1.0),
            (manifold_to_trimesh(dif_top.translate([0, 45, 78])), C_DIF, 1.0),
            (manifold_to_trimesh(led_bot.translate([0, 45, -45])), C_HOLD, 1.0),
            (manifold_to_trimesh(dif_bot.translate([0, 45, -78])), C_DIF, 1.0),
        ],
        os.path.join(OUT_DIR, "preview_04_exploded_assembly.png"),
        elev=22, azim=140,
        title="Exploded 3D-Printable Assembly (Zero-Support FDM Layout)"
    )

    print("\nALL STL FILES AND 3D PREVIEWS GENERATED SUCCESSFULLY!")


if __name__ == "__main__":
    main()