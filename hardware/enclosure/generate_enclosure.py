"""
Hearth Fall Detection (ESP32-S3-N16R8 v1.0)
Architectural Up-and-Down Wall-Sconce 3D-Printable Enclosure Generator

Fits:
- PCB: 136.0 x 110.0 x 1.6 mm (H1..H4 M3 mounting holes @ exact KiCad coords)
- Dual 24-LED WS2812B RGB Rings: ID = 72.0 mm, OD = 85.8 mm (Top + Bottom)
- 4S1P 18650 Battery Pack (74 x 72 x 21 mm)
- Front Sensors: PIR AM312, 20-deg downward-tilted VL53L1X + HLK-LD2410B, Touch TTP223, Buzzer vents
- Side USB-C flashing cutout aligned to J2, Rear 220VAC entry aligned to J1

Outputs (in D:\\FallDetection_S3R8\\hardware\\enclosure\\):
- 01_wall_backplate.stl        (Print flat, 0 supports)
- 02_main_lamp_shell.stl       (Print face-down, minimal/0 supports)
- 03_led_ring_holder_x2.stl    (Print 2x flat, 0 supports)
- 04_diffuser_disc_x2.stl      (Print 2x flat in White/Translucent PLA/PETG, 0 supports)
- 05_sensor_tilt_cradle.stl    (Print flat on back flange, 0 supports)
- 06_battery_4s_holder.stl     (Print flat on side/back, 0 supports)
- 00_full_assembly_preview.stl (Reference assembly view - do not print as one piece)
- preview_*.png                (4 high-res engineering preview renders)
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

OUT_DIR = r"D:\FallDetection_S3R8\hardware\enclosure"
os.makedirs(OUT_DIR, exist_ok=True)

# =============================================================================
# GLOBAL PARAMETRIC DIMENSIONS (mm)
# =============================================================================
W = 146.0          # Outer width  (X in [-73, +73])
D = 100.0          # Outer depth  (Y in [0, 100], Y=0 wall, Y=100 room front)
H = 194.0          # Outer height (Z in [0, 194])
WALL_SIDE = 3.0    # Left/right wall thickness
WALL_FRONT = 2.4   # Front wall thickness
WALL_END = 2.8     # Top/bottom end-plate thickness
BACK_T = 3.0       # Wall backplate thickness
CORNER_R = 8.0     # Smooth modern architectural outer corner radius (X-Z corners)
FRONT_BEVEL = 3.0  # Print-safe compound rounded fillet around entire front perimeter (starts at 45° off bed!)
REAR_CHAMFER = 1.0 # Subtle touch-safe rear perimeter bevel

# PCB exact geometry (from FallDetection_S3R8.kicad_pcb: 136.0 x 110.0 mm)
PCB_W = 136.0
PCB_H = 110.0
PCB_Z_TOP = 152.0  # PCB Y=0 (top edge, ESP32-S3 antenna + LED1_TOP) -> Lamp Z=152
PCB_Z_BOT = 42.0   # PCB Y=110 (bottom edge, LED2_BOT + HLK-20M05)   -> Lamp Z=42
PCB_Y_BACK = 11.0  # 3mm backplate + 8mm standoffs
PCB_T = 1.6

# Exact M3 PCB holes mapped to Lamp (X, Z) — verified directly from FallDetection_S3R8.kicad_pcb
PCB_HOLES = [
    (-63.50, 147.50),  # H1
    ( 63.50, 147.50),  # H2
    (-63.50,  46.50),  # H3
    ( 63.50,  46.50),  # H4
]

# Exact J2 (USB-C) & J1 (220VAC) mapped to Lamp coords
USB_Z = 118.00                    # J2 center Z
USB_Y = PCB_Y_BACK + PCB_T + 1.6  # 14.2 mm
AC_X  =  60.00                    # J1 center X
AC_Z  =  69.50                    # J1 center Z

# Dual 24-LED WS2812B RGB Ring parameters (user-specified!)
RGB_ID = 72.0      # Exact inner diameter
RGB_OD = 85.8      # Exact outer diameter
RGB_TOL = 0.30     # Radial FDM fit tolerance
RING_Y = 51.5      # Center Y of top & bottom circular light apertures (clears backplate & front wall!)
APERTURE_D = 88.0  # Outer circular cutout diameter in top & bottom faces

# Side-lock M3 screw coords (backplate <-> shell) strictly ABOVE & BELOW PCB (Z=42..152)!
SIDE_SCREW_Y = 8.5
SIDE_SCREW_ZS = [26.0, 168.0]

# Top/Bottom LED Ring Holder M3 mounting boss coords (around X=0, Y=50)
LED_EAR_OFF = 38.0  # ears at (X=+-38, Y=50+-38) -> clear of walls & backplate

# Front sensor cradle M3 mounting boss coords (Z=65.5 clears 60x34mm pill touch pocket at Z=42!)
SENSOR_BOSS_XS = [-26.0, 26.0]
SENSOR_BOSS_ZS = [65.5, 134.0]

# Battery cradle side-mount M3 coords on LEFT wall (X=-70): strictly OUTSIDE battery pocket (Z=48..125) for 100% open screwdriver access!
BAT_MOUNT_Y = 67.0
BAT_MOUNT_ZS = [40.5, 132.5]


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
    """Box with smoothly rounded corners in the X-Z plane (extruded along Y)."""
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
    # Extrude along +Z in local frame -> rotate -90 around X maps local (x, y, z) -> (x, z, -y);
    # since polygon is symmetric in Z, map local extrusion axis +Z onto +Y cleanly!
    return m3d.Manifold.extrude(cs, sy).rotate([-90.0, 0.0, 0.0]).translate([cx, cy - sy / 2.0, cz])


def rounded_outer_body(w, d, h, corner_r, front_bevel=3.0, rear_chamfer=1.0, seg=48):
    """Fully rounded 3D architectural lamp outer housing:
    - All 4 main X-Z corners rounded with R = corner_r (8.0 mm)
    - Entire front perimeter (Y = d-front_bevel .. d) smoothly rounded with a 45-deg-start print-safe compound fillet
    - Rear perimeter (Y = 0 .. rear_chamfer) softly beveled 45 deg for zero sharp edges
    """
    eps = 0.08
    slices = []
    # 1) Rear 45-deg soft bevel: Y=0 (inset=rear_chamfer) -> Y=rear_chamfer (inset=0)
    slices.append(rounded_box_y(w - 2 * rear_chamfer, eps, h - 2 * rear_chamfer, corner_r - rear_chamfer, 0.0, eps / 2.0, h / 2.0, seg=seg))
    slices.append(rounded_box_y(w, eps, h, corner_r, 0.0, rear_chamfer, h / 2.0, seg=seg))

    # 2) Front print-safe compound rounded fillet (Y = d-front_bevel .. d):
    # Smooth circular arc from 0 deg (Y = d-front_bevel) to 45 deg (Y = d-1.0), then straight 45-deg lead-in to print bed Y=d!
    y_start = d - front_bevel
    lead_in = min(1.0, front_bevel * 0.35)
    arc_span = front_bevel - lead_in  # 2.0 mm along Y
    r_arc = arc_span / math.sin(math.radians(45.0))  # ~2.828 mm
    n_steps = 7
    for i in range(n_steps + 1):
        ang = math.radians(45.0 * i / n_steps)
        yy = y_start + r_arc * math.sin(ang)
        ins = r_arc * (1.0 - math.cos(ang))
        slices.append(rounded_box_y(w - 2 * ins, eps, h - 2 * ins, corner_r - ins, 0.0, yy, h / 2.0, seg=seg))
    # Final front face at Y = d (exact 45-deg finish from last arc slice -> 0 overhang curl on build plate!)
    ins_end = r_arc * (1.0 - math.cos(math.radians(45.0))) + lead_in
    slices.append(rounded_box_y(w - 2 * ins_end, eps, h - 2 * ins_end, corner_r - ins_end, 0.0, d - eps / 2.0, h / 2.0, seg=seg))

    return m3d.Manifold.hull(m3d.Manifold.batch_boolean(slices, m3d.OpType.Add))


def stadium_slot_x(dy, dz, thickness_x, cx, cy, cz):
    """Horizontal/vertical rounded pill cutout along X axis."""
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
    """Rounded pill cutout along Y axis."""
    r = min(dx, dz) / 2.0
    if dx >= dz:
        c1 = cyl_y(r, thickness_y, cx + dx / 2.0 - r, cy, cz, seg=36)
        c2 = cyl_y(r, thickness_y, cx - dx / 2.0 + r, cy, cz, seg=36)
        return m3d.Manifold.hull(c1 + c2)
    else:
        c1 = cyl_y(r, thickness_y, cx, cy, cz + dz / 2.0 - r, seg=36)
        c2 = cyl_y(r, thickness_y, cx, cy, cz - dz / 2.0 + r, seg=36)
        return m3d.Manifold.hull(c1 + c2)


def manifold_to_trimesh(man: m3d.Manifold) -> trimesh.Trimesh:
    mesh = man.to_mesh()
    verts = np.asarray(mesh.vert_properties[:, :3], dtype=np.float64)
    faces = np.asarray(mesh.tri_verts, dtype=np.int64)
    return trimesh.Trimesh(vertices=verts, faces=faces, process=False)


def export_stl(man: m3d.Manifold, filename: str, print_transform=None, require_single_body=True):
    """Export Manifold to STL in optimal flat-on-bed print orientation (Z_min=0)."""
    m_out = print_transform(man) if print_transform else man
    n_parts = len(m_out.decompose())
    bb = m_out.bounding_box()
    # Shift so X,Y centered around 0 and Z_min = 0.0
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
# PART 1: WALL-MOUNT BACKPLATE + PCB TRAY (01_wall_backplate.stl)
# =============================================================================
def build_wall_backplate():
    tol = 0.35
    pw = (W - 2 * WALL_SIDE) - 2 * tol          # 139.3 mm
    ph = (H - 2 * WALL_END) - 2 * tol           # 187.7 mm
    pr = max(1.0, CORNER_R - WALL_SIDE - tol)   # 4.65 mm (matches rounded inner shell cavity!)
    base = rounded_box_y(pw, BACK_T, ph, pr, 0.0, BACK_T / 2.0, H / 2.0, seg=48)

    # 4x M3 PCB standoffs (Y = 2.0 .. 11.0 mm, embedded 1.0 mm into 3.0 mm baseplate -> 0 pinch edges!)
    parts = [base]
    for (hx, hz) in PCB_HOLES:
        parts.append(cyl_y(3.8, 9.0, hx, BACK_T + 3.5, hz, seg=40))
        # Base fillet rib collar for extra print strength (embedded 1.0 mm)
        parts.append(cyl_y(5.0, 3.0, hx, BACK_T + 0.5, hz, seg=40))

    # 4x Side-lock mounting flanges (embedded 1.0 mm into baseplate & inset 0.1 mm from outer X edge -> 100% 2-manifold!)
    flange_d = 11.5
    flange_t = 4.2
    flange_h = 16.0
    for sx in [-1, 1]:
        fx = sx * (pw / 2.0 - flange_t / 2.0 - 0.1)
        for sz in SIDE_SCREW_ZS:
            parts.append(box(flange_t, flange_d + 1.0, flange_h, fx, BACK_T + (flange_d - 1.0) / 2.0, sz))

    # Stiffening ribs cleanly positioned at Z=22 and Z=172 (embedded 0.5 mm into baseplate!)
    parts.append(box(pw - 36.0, 3.0, 2.5, 0.0, BACK_T + 1.0, 22.0))
    parts.append(box(pw - 36.0, 3.0, 2.5, 0.0, BACK_T + 1.0, 172.0))

    solid = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)

    # Subtract holes
    cuts = []
    # 1) PCB M3 standoff bores (Ø2.80 mm direct M3 self-tap bite into PLA/PETG)
    for (hx, hz) in PCB_HOLES:
        cuts.append(cyl_y(1.40, 12.0, hx, BACK_T + 4.5, hz, seg=32))

    # 2) 4x Side-lock M3 self-tapping holes (Ø2.80 mm for firm M3 bite)
    for sx in [-1, 1]:
        for sz in SIDE_SCREW_ZS:
            cuts.append(cyl_x(1.40, 14.0, sx * (pw / 2.0 - 2.0), SIDE_SCREW_Y, sz, seg=32))

    # 3) 2x Keyhole wall-mount slots (Top Z=172, Bottom Z=22) for M4 wall screws
    for kz in [172.0, 22.0]:
        # Lower entry hole Ø9.2 mm
        cuts.append(cyl_y(4.6, 10.0, 0.0, BACK_T / 2.0, kz - 4.5, seg=36))
        # Upper lock slot Ø4.6 mm (9 mm travel upward)
        cuts.append(stadium_slot_y(4.6, 12.0, 10.0, 0.0, BACK_T / 2.0, kz + 0.5))

    # 4) Rear 220VAC cable entry grommet slot (directly behind J1 AC_220V_2P!)
    cuts.append(stadium_slot_y(22.0, 14.0, 10.0, AC_X - 4.0, BACK_T / 2.0, AC_Z))

    # 5) Hidden rear ventilation slots near top & bottom (cooling HLK-20M05 & AMS1117-3.3)
    for vx in [-35.0, -25.0, -15.0, 15.0, 25.0, 35.0]:
        cuts.append(stadium_slot_y(4.0, 12.0, 10.0, vx, BACK_T / 2.0, 162.0))
        cuts.append(stadium_slot_y(4.0, 12.0, 10.0, vx, BACK_T / 2.0, 32.0))

    return solid - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)


# =============================================================================
# PART 2: MAIN ARCHITECTURAL LAMP SHELL (02_main_lamp_shell.stl)
# =============================================================================
def build_main_lamp_shell():
    outer = rounded_outer_body(W, D, H, CORNER_R, front_bevel=FRONT_BEVEL, rear_chamfer=REAR_CHAMFER, seg=48)

    # Hollow interior with matching rounded inner corners (R = 5.0 mm -> uniform 2.8-3.0 mm wall thickness!)
    inner_w = W - 2 * WALL_SIDE
    inner_d = D - WALL_FRONT
    inner_h = H - 2 * WALL_END
    inner_r = max(1.0, CORNER_R - WALL_SIDE)
    cavity = rounded_box_y(inner_w, inner_d + 2.0, inner_h, inner_r, 0.0, (inner_d - 2.0) / 2.0, H / 2.0, seg=48)
    shell = outer - cavity

    # Internal bosses to add BEFORE cutouts (each embedded 1.0 mm into host wall -> 100% fused 1-body manifold!):
    adds = [shell]

    # 1) 4x Top & 4x Bottom M3 bosses for LED Ring Holders (at X=+-38, Y=RING_Y+-38)
    # Embedded 1.0 mm into 2.8 mm end-plate -> extends 11.4 mm inward, PLUS 45-deg self-supporting gusset toward +Y (build plate)!
    for z_base, z_dir in [(WALL_END, 1), (H - WALL_END, -1)]:
        for bx in [-LED_EAR_OFF, LED_EAR_OFF]:
            for by in [RING_Y - LED_EAR_OFF, RING_Y + LED_EAR_OFF]:
                boss = cyl_z(4.2, 12.4, bx, by, z_base + z_dir * 5.2, seg=32)
                adds.append(boss)
                if by > RING_Y:
                    # Front bosses (Y=89.5): bridge cleanly straight onto inner front wall (Y=97.6), embedded 0.8mm into end-plate!
                    gusset = m3d.Manifold.hull(
                        cyl_z(3.2, 12.2, bx, by, z_base + z_dir * 5.3, seg=24)
                        + box(6.4, 2.0, 12.2, bx, D - WALL_FRONT + 0.2, z_base + z_dir * 5.3)
                    )
                else:
                    # Rear bosses (Y=13.5): 45-deg self-supporting ramp toward +Y & outward X, embedded 0.8mm into end-plate!
                    sx_out = 1.0 if bx > 0 else -1.0
                    gusset = m3d.Manifold.hull(
                        cyl_z(2.8, 12.2, bx, by + 1.4, z_base + z_dir * 5.3, seg=24)
                        + box(5.6, 2.0, 1.6, bx + sx_out * 5.5, by + 12.8, z_base - z_dir * 0.2)
                    )
                adds.append(gusset)

    # 2) 4x Internal M3 bosses on front wall inner face (embedded 1.0 mm into 2.4 mm front wall -> 7.0 mm inward!)
    for bx in SENSOR_BOSS_XS:
        for bz in SENSOR_BOSS_ZS:
            adds.append(cyl_y(4.0, 8.0, bx, D - WALL_FRONT - 3.0, bz, seg=32))

    # 3) PIR AM312 internal press-fit retention collar (embedded 1.0 mm into front wall!)
    adds.append(cyl_y(8.5, 6.5, 0.0, D - WALL_FRONT - 2.25, 148.0, seg=48))

    # 4) 2x Internal M3 bosses on LEFT side wall + 45-deg print gusset toward +Y (embedded 0.8mm into left wall!)
    for bz in BAT_MOUNT_ZS:
        boss = cyl_x(4.2, 7.0, -W / 2.0 + WALL_SIDE + 2.5, BAT_MOUNT_Y, bz, seg=32)
        gusset = m3d.Manifold.hull(
            cyl_x(3.0, 6.8, -W / 2.0 + WALL_SIDE + 2.6, BAT_MOUNT_Y + 1.0, bz, seg=24)
            + box(1.6, 2.0, 6.0, -W / 2.0 + WALL_SIDE - 0.2, BAT_MOUNT_Y + 9.5, bz)
        )
        adds.append(boss + gusset)

    # 5) 4x Corner rear stop tabs with 45-deg chamfered underside toward +Y (clear of R=5.0 inner corner!)
    for sx in [-55.0, 55.0]:
        for z_base, z_dir in [(WALL_END, 1), (H - WALL_END, -1)]:
            tab = m3d.Manifold.hull(
                box(16.0, 2.2, 3.4, sx, BACK_T + 1.1, z_base + z_dir * 0.7)
                + box(16.0, 2.2, 1.0, sx, BACK_T + 4.5, z_base - z_dir * 0.3)
            )
            adds.append(tab)

    shell = m3d.Manifold.batch_boolean(adds, m3d.OpType.Add)

    # Cutouts:
    cuts = []

    # 1) Top & Bottom circular light apertures (Ø88.0 mm centered at X=0, Y=RING_Y)
    cuts.append(cyl_z(APERTURE_D / 2.0, 12.0, 0.0, RING_Y, 0.0, seg=96))
    cuts.append(cyl_z(APERTURE_D / 2.0, 12.0, 0.0, RING_Y, H, seg=96))

    # 2) M3 self-tapping screw bores in Top & Bottom LED holder bosses (Ø2.80 mm, OPEN cleanly past boss tips!)
    for z_base, z_dir in [(WALL_END, 1), (H - WALL_END, -1)]:
        for bx in [-LED_EAR_OFF, LED_EAR_OFF]:
            for by in [RING_Y - LED_EAR_OFF, RING_Y + LED_EAR_OFF]:
                cuts.append(cyl_z(1.40, 11.0, bx, by, z_base + z_dir * 7.5, seg=28))

    # 3) M3 self-tapping screw bores in Front Sensor Cradle bosses (Ø2.80 mm, OPEN past boss tips, blind outside!)
    for bx in SENSOR_BOSS_XS:
        for bz in SENSOR_BOSS_ZS:
            cuts.append(cyl_y(1.40, 8.0, bx, D - WALL_FRONT - 4.5, bz, seg=28))

    # 4) M3 self-tapping screw bores in Left-wall Battery Holder bosses (Ø2.80 mm, OPEN past boss tips, blind outside!)
    for bz in BAT_MOUNT_ZS:
        cuts.append(cyl_x(1.40, 6.5, -W / 2.0 + WALL_SIDE + 4.25, BAT_MOUNT_Y, bz, seg=28))

    # 5) 4x Side-lock M3 countersunk clearance holes (left & right walls at Y=8.5, Z=26 & 168)
    for sx in [-1, 1]:
        for sz in SIDE_SCREW_ZS:
            # Through hole Ø3.4 mm
            cuts.append(cyl_x(1.7, 10.0, sx * (W / 2.0 - 1.5), SIDE_SCREW_Y, sz, seg=28))
            # Outer countersink Ø6.2 mm, 1.4 mm deep
            cuts.append(cyl_x(3.1, 1.6, sx * (W / 2.0 - 0.7), SIDE_SCREW_Y, sz, seg=28))

    # 6) Generous USB-C flashing port slot on LEFT wall (15.0 x 9.0 mm aligned to J2 -> clears thick USB-C boots!)
    cuts.append(stadium_slot_x(9.0, 15.0, 10.0, -W / 2.0 + 1.5, USB_Y, USB_Z))

    # 7) Front Sensor Features:
    # 7a) PIR AM312 Fresnel dome hole (Ø12.5 mm through front wall & collar)
    cuts.append(cyl_y(6.25, 16.0, 0.0, D - 3.0, 148.0, seg=48))
    # 7b) VL53L1X optical window (16 x 12.5 mm angled 20 deg down, ray-traced to exact beam centerline Z=120.1!)
    tof_beam = box(16.0, 16.0, 12.5).rotate([-20.0, 0.0, 0.0]).translate([0.0, D - 1.2, 120.1])
    cuts.append(tof_beam)
    # 7c) HLK-LD2410B 24 GHz stealth pocket (thins front wall internally from 2.4 -> 1.6 mm, INVISIBLE outside!)
    cuts.append(box(42.0, 1.0, 26.0, 0.0, D - 1.6 - 0.5, 84.0))
    # 7d) Large Pill-Shaped Capacitive Touch Zone (Z=42.0, 60x34mm internal copper-tape pocket @ 1.2mm thin!)
    cuts.append(stadium_slot_y(60.0, 34.0, 2.4, 0.0, D - 1.2 - 1.2, 42.0))
    # Subtle 0.5 mm debossed horizontal pill ring on outer front face (56 x 28 mm tactile outline!)
    touch_pill_outer = stadium_slot_y(56.0, 28.0, 1.0, 0.0, D, 42.0)
    touch_pill_inner = stadium_slot_y(52.4, 24.4, 1.8, 0.0, D, 42.0)
    cuts.append(touch_pill_outer - touch_pill_inner)

    # 8) Buzzer acoustic louver grille on lower-LEFT wall (5 crisp slots at Z=58..76, Y=62..78)
    for i in range(5):
        cuts.append(stadium_slot_x(16.0, 1.8, 10.0, -W / 2.0 + 1.5, 70.0, 58.0 + i * 4.2))

    # 9) Hidden thermal convection slots on RIGHT side wall near rear (cooling HLK-20M05 & AMS1117)
    for i in range(6):
        cuts.append(stadium_slot_x(2.2, 14.0, 10.0, W / 2.0 - 1.5, 20.0 + i * 4.2, 72.0))

    return shell - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)


# =============================================================================
# PART 3: 24-LED RGB RING HOLDER + MIXING PLENUM (03_led_ring_holder_x2.stl)
# Exact fit for ID = 72.0 mm, OD = 85.8 mm! Print 2 copies (Top & Bottom).
# =============================================================================
def build_led_ring_holder():
    # Built locally centered at (0, 0) with bottom flange at Z=0, extending to Z=13.1 mm
    # Generous outsource-print-friendly channel for RGB Ring (ID=72.0 mm, OD=85.8 mm):
    #   - Inner lip shrunk inward:  OD = 69.6 mm (1.2 mm radial clearance inside 72.0 mm ring ID!)
    #   - Outer pocket expanded:    ID = 87.8 mm (1.0 mm radial clearance outside 85.8 mm ring OD!)
    #   -> Drops in smoothly regardless of external print shop tolerances; secure with hot glue / tape!
    outer_r = APERTURE_D / 2.0 + 1.8       # 45.8 mm (OD 91.6 mm collar, 1.9 mm wall thickness, clears front wall!)
    pocket_outer_r = RGB_OD / 2.0 + 1.00   # 43.9 mm (ID 87.8 mm for 85.8 mm RGB ring)
    pocket_inner_r = RGB_ID / 2.0 - 1.20   # 34.8 mm (OD 69.6 mm inner lip for 72.0 mm ID)
    plenum_h = 10.5                        # 10.5 mm light-mixing cavity between LEDs & diffuser
    floor_t = 2.6                          # Floor behind LED PCB
    total_h = plenum_h + floor_t           # 13.1 mm

    # Main cylindrical plenum body
    body = cyl_z(outer_r, total_h, 0.0, 0.0, total_h / 2.0, seg=96)

    # 4x Mounting ears matching shell bosses at (+-38, +-38) — positioned at Z = plenum_h .. total_h (above shell boss tips!)
    ears = []
    for ex in [-LED_EAR_OFF, LED_EAR_OFF]:
        for ey in [-LED_EAR_OFF, LED_EAR_OFF]:
            ear = m3d.Manifold.hull(
                cyl_z(5.0, 3.0, ex, ey, total_h - 1.5, seg=32) +
                cyl_z(5.0, 3.0, ex * 0.72, ey * 0.72, total_h - 1.5, seg=32)
            )
            ears.append(ear)
    solid = m3d.Manifold.batch_boolean([body] + ears, m3d.OpType.Add)

    # Subtract:
    cuts = []
    # 1) Light-mixing cavity (Z = 0 .. plenum_h, diameter 87.8 mm — generously accepts 85.8 mm RGB ring!)
    cuts.append(cyl_z(pocket_outer_r, plenum_h + 1.0, 0.0, 0.0, plenum_h / 2.0 - 0.5, seg=96))
    # 2) Central weight-saving & ventilation bore inside the inner lip (Ø62.4 mm through floor)
    cuts.append(cyl_z(31.2, total_h + 4.0, 0.0, 0.0, total_h / 2.0, seg=72))
    # 3) 4x M3 clearance holes (Ø3.4 mm) in mounting ears
    for ex in [-LED_EAR_OFF, LED_EAR_OFF]:
        for ey in [-LED_EAR_OFF, LED_EAR_OFF]:
            cuts.append(cyl_z(1.7, 10.0, ex, ey, total_h - 1.5, seg=28))
    # 4) 3x Wire pass-through slots (5.5 x 4.0 mm) in ring channel floor at radius 39.5 mm
    for deg in [0, 120, 240]:
        rad = math.radians(deg)
        wx, wy = 39.5 * math.cos(rad), 39.5 * math.sin(rad)
        slot = box(5.5, 4.0, floor_t + 4.0).rotate([0, 0, deg]).translate([wx, wy, plenum_h + floor_t / 2.0])
        cuts.append(slot)

    res = solid - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)

    # Add inner centering ring lip (OD 69.6 mm, ID 64.4 mm -> 2.6 mm wall, height 3.2 mm inside plenum)
    center_lip = (
        cyl_z(pocket_inner_r, 3.2, 0.0, 0.0, plenum_h - 1.6, seg=96) -
        cyl_z(32.2, 4.0, 0.0, 0.0, plenum_h - 1.6, seg=72)
    )
    return res + center_lip


# =============================================================================
# PART 4: SNAP-IN LIGHT DIFFUSER DISC (04_diffuser_disc_x2.stl)
# Print 2 copies in Matte White or Translucent PLA/PETG (100% infill / 0.2mm).
# =============================================================================
def build_diffuser_disc():
    # Continuous solid base (Z=0..3.6) + inner flange (Z=0..1.4), recessed cleanly from top (Z=1.2..5.0)!
    # 0.40 mm radial clearance (OD 87.2 mm in Ø88.0 mm aperture) for guaranteed outsourced-print drop-in fit!
    flange = cyl_z(45.0, 1.4, 0.0, 0.0, 0.7, seg=96)
    step = cyl_z(APERTURE_D / 2.0 - 0.40, 3.6, 0.0, 0.0, 1.8, seg=96)
    recess = cyl_z(41.5, 4.0, 0.0, 0.0, 1.2 + 2.0, seg=96)
    return (flange + step) - recess


# =============================================================================
# PART 5: INTERNAL 20-DEG DOWNWARD-TILTED SENSOR CRADLE (05_sensor_tilt_cradle.stl)
# Holds VL53L1X (20° down), HLK-LD2410B (20° down), and TTP223 (flat touch backer).
# =============================================================================
def build_sensor_tilt_cradle():
    # Mounting back-frame sits at Y = 87.6 .. 90.6 (bolted flush to the 4x M3 front-wall bosses at Y=90.6)
    y_flange = D - WALL_FRONT - 7.0  # 90.6 mm (mates cleanly with boss tips!)
    flange_t = 3.0
    y_back = y_flange - flange_t     # 87.6 mm (dead-flat 3D print bed plane!)

    # Vertical open frame spanning X=[-31, +31], Z=[30, 140]
    frame_outer = box(62.0, flange_t, 110.0, 0.0, y_flange - flange_t / 2.0, 85.0)
    # Lighten & leave open window in center of frame
    frame_cut1 = box(44.0, flange_t + 2.0, 22.0, 0.0, y_flange - flange_t / 2.0, 122.0)
    frame_cut2 = box(44.0, flange_t + 2.0, 24.0, 0.0, y_flange - flange_t / 2.0, 84.0)
    frame_cut3 = box(40.0, flange_t + 2.0, 14.0, 0.0, y_flange - flange_t / 2.0, 52.0)
    frame = frame_outer - (frame_cut1 + frame_cut2 + frame_cut3)

    # 1) Upper 20° downward-tilted cradle for VL53L1X (fits GY-530 25x11mm & Pololu 18x13mm)
    # Center (Y=91.2, Z=122.9) ray-traces chip beam dead-center through front window Z=120.1 (full 27° FoV clear!)
    tof_plate = box(31.0, 2.4, 18.0)
    tof_lip_b = box(31.0, 4.8, 2.2, 0.0, 2.4, -7.9) - box(18.0, 6.0, 4.0, 0.0, 2.4, -7.9)
    tof_lip_l = box(2.4, 4.8, 18.0, -14.3, 2.4, 0.0)
    tof_lip_r = box(2.4, 4.8, 18.0, 14.3, 2.4, 0.0)
    tof_zt = box(3.0, 6.0, 5.0, -9.5, 0.0, 0.0) + box(3.0, 6.0, 5.0, 9.5, 0.0, 0.0)
    tof_cradle = ((tof_plate + tof_lip_b + tof_lip_l + tof_lip_r) - tof_zt).rotate([-20.0, 0.0, 0.0]).translate([0.0, y_flange + 0.6, 122.9])
    # Robust side arms solidly connecting cradle (X=+-14.5) into outer frame (X=+-26.0), flush with back bed Y=87.6!
    tof_s1 = box(12.0, 5.5, 14.0, -20.0, y_back + 2.75, 122.9)
    tof_s2 = box(12.0, 5.5, 14.0,  20.0, y_back + 2.75, 122.9)

    # 2) Lower 20° downward-tilted cradle for HLK-LD2410B (35x7mm) / LD2410C (22x16mm)
    rad_plate = box(40.6, 2.4, 19.0)
    rad_lip_b = box(40.6, 5.0, 2.2, 0.0, 2.5, -8.4) - box(16.0, 6.5, 4.0, 0.0, 2.5, -8.4)
    rad_lip_l = box(2.4, 5.0, 19.0, -19.1, 2.5, 0.0)
    rad_lip_r = box(2.4, 5.0, 19.0, 19.1, 2.5, 0.0)
    rad_zt = box(3.0, 6.0, 5.0, -12.0, 0.0, 0.0) + box(3.0, 6.0, 5.0, 12.0, 0.0, 0.0)
    rad_cradle = ((rad_plate + rad_lip_b + rad_lip_l + rad_lip_r) - rad_zt).rotate([-20.0, 0.0, 0.0]).translate([0.0, y_flange + 0.6, 83.5])
    rad_s1 = box(9.0, 5.5, 15.0, -22.5, y_back + 2.75, 83.5)
    rad_s2 = box(9.0, 5.5, 15.0,  22.5, y_back + 2.75, 83.5)

    # 3) Wide Pill-Touch Backing Bridge pressing TTP223 (15x11x2.5mm) + Copper Tape (55x28mm) flush at Z=42
    # Leaves exact 2.6 mm clearance from inner touch wall (Y=98.8) -> 1.6mm PCB + 0.9mm IC + 0.1mm tape (no IC crush!)
    touch_bridge = box(54.0, 3.0, 16.0, 0.0, y_flange - 1.5, 42.0)
    push_d = (D - 1.2 - 2.6) - y_flange
    touch_pad_push = box(42.0, push_d, 14.0, 0.0, y_flange + push_d / 2.0, 42.0)
    touch_wire_notch = box(12.0, push_d + 2.0, 6.0, 0.0, y_flange + push_d / 2.0, 36.0)

    solid = m3d.Manifold.batch_boolean(
        [frame, tof_cradle, tof_s1, tof_s2, rad_cradle, rad_s1, rad_s2, touch_bridge, touch_pad_push],
        m3d.OpType.Add,
    ) - touch_wire_notch

    # Subtract 4x M3 clearance holes at SENSOR_BOSS coords
    cuts = []
    for bx in SENSOR_BOSS_XS:
        for bz in SENSOR_BOSS_ZS:
            cuts.append(cyl_y(1.7, 12.0, bx, y_flange, bz, seg=28))
    # Trim anything protruding past inner front wall Y = D - WALL_FRONT (97.6)
    cuts.append(box(120.0, 30.0, 160.0, 0.0, D - WALL_FRONT + 15.0, 95.0))
    # Trim anything protruding behind flat back bed Y = y_back (87.6) -> guarantees 100% dead-flat bed contact!
    cuts.append(box(120.0, 30.0, 160.0, 0.0, y_back - 15.0, 95.0))
    return solid - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)


# =============================================================================
# PART 6: 4S 18650 BATTERY HOLDER CRADLE (06_battery_4s_holder.stl)
# Rear-loading cradle (drops straight in from open rear Y=0!) with generous hand-soldered wire clearance
# Interior: 87.5 (X) x 26.0 (Y) x 74.0 (Z) mm, + 2 external M3 ears OUTSIDE pocket (Z=40.5 & 132.5)!
# =============================================================================
def build_battery_4s_holder():
    # Positioned at X in [-61.5 .. +31.0], Y in [45.5 .. 74.5], Z in [47.0 .. 126.0]
    # Leaves 8.9 mm thermal/HV air gap behind HLK-20M05 (Y<=36.6) & 13.1 mm air gap before Sensor Cradle (Y>=87.6)!
    bx0, bx1 = -61.5, 31.0    # outer width 92.5 -> internal 87.5 (+10 mm wider for hand-soldered leads!)
    by0, by1 = 45.5, 74.5     # outer depth 29.0 -> internal 26.0, solid 3.0mm front wall at Y=71.5..74.5, OPEN toward rear Y=45.5!
    bz0, bz1 = 47.0, 126.0    # outer height 79.0 -> internal 74.0 (full top+bottom lip retains pack securely!)
    cx, cy, cz = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0, (bz0 + bz1) / 2.0

    outer = box(bx1 - bx0, by1 - by0, bz1 - bz0, cx, cy, cz)
    # Open toward rear (-Y, Y=45.5) so 4S battery slides straight in & out cleanly without hitting top LED holder!
    pocket = box(87.5, 29.0, 74.0, cx, by0 + 11.5, cz)
    # Right-side wire exit notch open toward rear so thick hand-soldered power leads exit freely without pinching!
    wire_exit_right = box(10.0, 20.0, 48.0, bx1, by0 + 8.0, cz)
    # Lightening / inspection cutout on front wall while leaving strong zip-tie bridges
    holder = outer - pocket - wire_exit_right

    # 2x External Left-Wall Mounting Ears strictly OUTSIDE battery pocket (Z=40.5 below & Z=132.5 above!)
    # Flush with solid front wall (Y=74.5 -> Z_bed=0 print bed) for 0 overhang AND 100% wide-open screwdriver access!
    ear_y0 = BAT_MOUNT_Y - 7.0  # 60.0 .. 74.5 mm (14.5 mm deep)
    ear_bot = box(2.5, by1 - ear_y0, 15.0, -62.75, (ear_y0 + by1) / 2.0, 42.0)
    ear_top = box(2.5, by1 - ear_y0, 15.0, -62.75, (ear_y0 + by1) / 2.0, 131.0)
    # Flush tie-in webs on flat front bed plane (Y=71.5..74.5) stiffening ears into pocket frame
    web_bot = box(14.0, 3.0, 15.0, -57.0, by1 - 1.5, 42.0)
    web_top = box(14.0, 3.0, 15.0, -57.0, by1 - 1.5, 131.0)
    solid = m3d.Manifold.batch_boolean([holder, ear_bot, ear_top, web_bot, web_top], m3d.OpType.Add)

    # Subtract 2x M3 clearance holes (Ø3.4 mm) in external ears + 4x zip-tie strap slots on front wall (Y=71.5..74.5)
    cuts = []
    for bz in BAT_MOUNT_ZS:
        cuts.append(cyl_x(1.7, 16.0, -62.75, BAT_MOUNT_Y, bz, seg=28))
    for zt_z in [68.0, 105.0]:
        for zt_x in [-46.0, 16.0]:
            cuts.append(box(4.0, 10.0, 9.0, zt_x, by1 - 1.5, zt_z))
    return solid - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)


# =============================================================================
# REFERENCE VISUALIZATION DUMMIES (PCB, 2x RGB RINGS, 4S BATTERY) FOR PREVIEW
# =============================================================================
def build_reference_dummies():
    pcb = box(PCB_W, PCB_T, PCB_H, 0.0, PCB_Y_BACK + PCB_T / 2.0, (PCB_Z_TOP + PCB_Z_BOT) / 2.0)
    # Exact U4 (HLK-20M05) footprint bounds from FallDetection_S3R8.kicad_pcb: X=[-18.5..+41.5], Z=[44.5..80.5], H=24mm
    hlk = box(60.0, 24.0, 36.0, 11.5, PCB_Y_BACK + PCB_T + 12.0, 62.5)
    # Exact U1 (ESP32-S3-WROOM-1) bounds: X=[-44..+4], Z=[124..165.2]
    esp = box(48.0, 3.5, 41.2, -20.0, PCB_Y_BACK + PCB_T + 1.75, 144.6)
    pcb_assy = pcb + hlk + esp

    ring_shape = cyl_z(RGB_OD / 2.0, 3.2, 0.0, RING_Y, 0.0, seg=96) - cyl_z(RGB_ID / 2.0, 4.0, 0.0, RING_Y, 0.0, seg=96)
    ring_bot = ring_shape.translate([0.0, 0.0, WALL_END + 1.5 + 10.5 - 1.6])
    ring_top = ring_shape.translate([0.0, 0.0, H - WALL_END - 1.5 - 10.5 + 1.6])

    cells = [cyl_z(9.1, 65.0, -45.5 + i * 19.0, 60.0, 86.5, seg=32) for i in range(4)]
    bat_assy = m3d.Manifold.batch_boolean(cells, m3d.OpType.Add)
    return pcb_assy, ring_bot + ring_top, bat_assy


# =============================================================================
# MATPLOTLIB 3D SHADED ENGINEERING PREVIEW RENDERER
# =============================================================================
def render_scene(meshes_colors, out_png, elev=22, azim=-48, title=""):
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
    print("=== BUILDING HEARTH FALL DETECTION WALL-SCONCE ENCLOSURE ===")
    backplate = build_wall_backplate()
    shell = build_main_lamp_shell()
    led_holder_local = build_led_ring_holder()
    diffuser_local = build_diffuser_disc()
    sensor_cradle = build_sensor_tilt_cradle()
    battery_holder = build_battery_4s_holder()

    # Installed positions of LED holders & diffusers inside the lamp assembly (ZERO overlap!)
    # Bottom diffuser: flange at Z = 2.8..4.2, step at Z = 0.6..2.8 (recessed 0.6 mm cleanly inside bottom bezel!)
    # Bottom LED holder: plenum at Z = 4.3..14.8, ears at Z = 14.3..17.3 resting flush on shell boss tips at Z=14.2!
    dif_bot = diffuser_local.rotate([180.0, 0.0, 0.0]).translate([0.0, RING_Y, WALL_END + 1.4])
    led_bot = led_holder_local.translate([0.0, RING_Y, WALL_END + 1.5])
    dif_top = diffuser_local.translate([0.0, RING_Y, H - WALL_END - 1.4])
    led_top = led_holder_local.rotate([180.0, 0.0, 0.0]).translate([0.0, RING_Y, H - WALL_END - 1.5])

    # Export all 6 printable STLs in VERIFIED FLAT-ON-BED PRINT ORIENTATION (right-hand rule: +90 X maps +Y->+Z, -90 X maps +Y->-Z)!
    print("\n=== EXPORTING PRINT-READY WATERTIGHT STL FILES ===")
    # 1. Backplate: flat back face Y=0 on Z=0 bed (+90 X -> standoffs grow UP along +Z!)
    export_stl(backplate, "01_wall_backplate.stl", lambda m: m.rotate([90.0, 0.0, 0.0]))
    # 2. Main Shell: flat front face Y=100 on Z=0 bed (-90 X -> walls & gussets grow UP along +Z!)
    export_stl(shell, "02_main_lamp_shell.stl", lambda m: m.rotate([-90.0, 0.0, 0.0]))
    # 3. LED Ring Holder: flat floor on Z=0 bed (180 X -> plenum walls grow UP along +Z!)
    export_stl(led_holder_local, "03_led_ring_holder_x2.stl", lambda m: m.rotate([180.0, 0.0, 0.0]))
    # 4. Diffuser Disc: flat outer face on Z=0 bed (already flat!)
    export_stl(diffuser_local, "04_diffuser_disc_x2.stl")
    # 5. Sensor Tilt Cradle: flat back frame Y=87.6 on Z=0 bed (+90 X -> cradles grow UP along +Z!)
    export_stl(sensor_cradle, "05_sensor_tilt_cradle.stl", lambda m: m.rotate([90.0, 0.0, 0.0]))
    # 6. 4S Battery Holder: flat solid front wall Y=74.5 on Z=0 bed (-90 X -> open rear pocket & ears grow UP with 0 overhang!)
    export_stl(battery_holder, "06_battery_4s_holder.stl", lambda m: m.rotate([-90.0, 0.0, 0.0]))

    # Export combined reference assembly STL (multi-part preview)
    full_assy = m3d.Manifold.batch_boolean(
        [backplate, shell, led_bot, led_top, dif_bot, dif_top, sensor_cradle, battery_holder],
        m3d.OpType.Add,
    )
    export_stl(full_assy, "00_full_assembly_preview.stl", require_single_body=False)

    # Build reference internal hardware dummies (PCB, 2x RGB rings, 4S battery) for collision & visual check
    pcb_d, rings_d, bat_d = build_reference_dummies()

    # Automatic 3D boolean interference verification across ALL 11 parts!
    print("\n=== 3D BOOLEAN COLLISION VERIFICATION (ALL 11 SOLIDS) ===")
    named = [
        ("backplate", backplate), ("shell", shell), ("led_bot", led_bot), ("led_top", led_top),
        ("dif_bot", dif_bot), ("dif_top", dif_top), ("sensor_cradle", sensor_cradle),
        ("battery_holder", battery_holder), ("pcb+hlk+esp", pcb_d), ("rgb_rings", rings_d), ("cells_4s", bat_d),
    ]
    collisions = 0
    for i in range(len(named)):
        for j in range(i + 1, len(named)):
            ov = named[i][1] ^ named[j][1]
            vol = ov.volume()
            if vol > 0.5:
                print(f"  [COLLISION!] {named[i][0]} <-> {named[j][0]}: {vol:.2f} mm3")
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
    tm_bat_h = manifold_to_trimesh(battery_holder)
    tm_pcb = manifold_to_trimesh(pcb_d)
    tm_rings = manifold_to_trimesh(rings_d)
    tm_cells = manifold_to_trimesh(bat_d)

    # Colors (high-contrast matte studio palette so every slot & recess reads crisply!)
    C_SHELL = (0.34, 0.37, 0.42)  # Matte charcoal architectural slate
    C_BACK  = (0.45, 0.50, 0.56)
    C_DIF   = (0.96, 0.97, 0.99)  # Frosted white diffuser
    C_HOLD  = (0.25, 0.48, 0.78)  # Blue-steel internal bracket
    C_SENS  = (0.88, 0.48, 0.16)  # Orange sensor cradle
    C_BATH  = (0.58, 0.32, 0.74)  # Purple battery cradle
    C_PCB   = (0.14, 0.54, 0.28)  # KiCad green PCB
    C_RING  = (0.96, 0.78, 0.16)  # Gold/RGB LED ring
    C_CELL  = (0.16, 0.68, 0.78)  # Cyan 18650 cells

    # View 1: Architectural Exterior Front-Iso (shows sleek wall sconce + top diffuser + front sensors + USB-C)
    render_scene(
        [(tm_shell, C_SHELL, 1.0), (tm_back, C_BACK, 1.0), (tm_dif_t, C_DIF, 1.0), (tm_dif_b, C_DIF, 1.0)],
        os.path.join(OUT_DIR, "preview_01_exterior_iso.png"),
        elev=20, azim=128,
        title="Hearth Fall Detection Wall Sconce (146 x 100 x 194 mm) - Front-Left Iso"
    )

    # View 2: Bottom-Front Iso (shows recessed downlight diffuser, touch ring, PIR/VL53L1X, USB-C, buzzer vents)
    render_scene(
        [(tm_shell, C_SHELL, 1.0), (tm_back, C_BACK, 1.0), (tm_dif_b, C_DIF, 1.0), (tm_led_b, C_HOLD, 1.0)],
        os.path.join(OUT_DIR, "preview_02_bottom_detail.png"),
        elev=-24, azim=132,
        title="Bottom Up/Down Diffuser Aperture + Left USB-C & Buzzer Vents"
    )

    # View 3: Internal X-Ray / Cutaway (Translucent shell showing PCB, 2x RGB rings, 4S battery & 20° Sensor Cradle!)
    render_scene(
        [
            (tm_back, C_BACK, 0.9),
            (tm_pcb, C_PCB, 1.0),
            (tm_cells, C_CELL, 1.0),
            (tm_bat_h, C_BATH, 0.85),
            (tm_rings, C_RING, 1.0),
            (tm_led_t, C_HOLD, 0.85),
            (tm_led_b, C_HOLD, 0.85),
            (tm_sens, C_SENS, 0.95),
            (tm_shell, C_SHELL, 0.16),
        ],
        os.path.join(OUT_DIR, "preview_03_internal_xray.png"),
        elev=18, azim=35,
        title="Internal Fitment: 136x110mm PCB + Dual Ø85.8mm RGB Rings + 4S Pack + 20° Sensors"
    )

    # View 4: Exploded Assembly View (all 6 printable parts clearly separated!)
    render_scene(
        [
            (manifold_to_trimesh(backplate.translate([0, -75, 0])), C_BACK, 1.0),
            (manifold_to_trimesh(pcb_d.translate([0, -35, 0])), C_PCB, 1.0),
            (manifold_to_trimesh(battery_holder.translate([-10, -5, 0])), C_BATH, 1.0),
            (manifold_to_trimesh(shell.translate([0, 45, 0])), C_SHELL, 0.88),
            (manifold_to_trimesh(sensor_cradle.translate([0, 120, 0])), C_SENS, 1.0),
            (manifold_to_trimesh(led_top.translate([0, 45, 45])), C_HOLD, 1.0),
            (manifold_to_trimesh(dif_top.translate([0, 45, 78])), C_DIF, 1.0),
            (manifold_to_trimesh(led_bot.translate([0, 45, -45])), C_HOLD, 1.0),
            (manifold_to_trimesh(dif_bot.translate([0, 45, -78])), C_DIF, 1.0),
        ],
        os.path.join(OUT_DIR, "preview_04_exploded_assembly.png"),
        elev=22, azim=38,
        title="Exploded 6-Part 3D-Printable Assembly (Zero-Support FDM Layout)"
    )

    print("\nALL STL FILES AND 3D PREVIEWS GENERATED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
