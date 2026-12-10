import os
import sys

openems_dir = os.environ.get('OPENEMS_INSTALL_PATH', r'C:\openEMS')
os.environ['OPENEMS_INSTALL_PATH'] = openems_dir
os.environ['PATH'] = openems_dir + ';' + os.path.join(openems_dir, 'bin') + ';' + os.environ.get('PATH', '')
if hasattr(os, 'add_dll_directory'):
    for sub in ['', 'bin']:
        dll_path = os.path.join(openems_dir, sub)
        if os.path.isdir(dll_path):
            os.add_dll_directory(dll_path)

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from CSXCAD import ContinuousStructure
from openEMS import openEMS
from openEMS.physical_constants import EPS0, C0

unit = 1e-3
f0 = 3.5e9
fc = 1.0e9

patch_width = 28.62
patch_length = 22.46
sub_epsR = 3.48
sub_tand = 0.0037
sub_kappa = sub_tand * 2 * np.pi * f0 * EPS0 * sub_epsR
sub_width = 55.0
sub_length = 55.0
sub_thickness = 1.524
sub_cells = 4

feed_pos = -3.2
feed_R = 50.0

SimBox = np.array([140.0, 140.0, 100.0])
Sim_Path = os.path.join(os.getcwd(), 'sim_patch_5g_3500MHz')
os.makedirs(Sim_Path, exist_ok=True)

FDTD = openEMS(NrTS=30000, EndCriteria=1e-4)
FDTD.SetGaussExcite(f0, fc)
FDTD.SetBoundaryCond(['MUR', 'MUR', 'MUR', 'MUR', 'MUR', 'MUR'])

CSX = ContinuousStructure()
FDTD.SetCSX(CSX)
mesh = CSX.GetGrid()
mesh.SetDeltaUnit(unit)

mesh_res = (C0 / (f0 + fc)) / unit / 20.0
mesh.AddLine('x', [-SimBox[0]/2, -sub_length/2, -patch_length/2, feed_pos, patch_length/2, sub_length/2, SimBox[0]/2])
mesh.AddLine('y', [-SimBox[1]/2, -sub_width/2, -patch_width/2, 0, patch_width/2, sub_width/2, SimBox[1]/2])
mesh.AddLine('z', np.linspace(0, sub_thickness, sub_cells + 1))
mesh.AddLine('z', [-SimBox[2]/2, SimBox[2]/2])
mesh.SmoothMeshLines('all', mesh_res, 1.3)

patch = CSX.AddMetal('patch')
patch.AddBox(priority=10, start=[-patch_length/2, -patch_width/2, sub_thickness], stop=[patch_length/2, patch_width/2, sub_thickness])

substrate = CSX.AddMaterial('RO4350B', epsilon=sub_epsR, kappa=sub_kappa)
substrate.AddBox(priority=0, start=[-sub_length/2, -sub_width/2, 0], stop=[sub_length/2, sub_width/2, sub_thickness])

gnd = CSX.AddMetal('gnd')
gnd.AddBox(priority=10, start=[-sub_length/2, -sub_width/2, 0], stop=[sub_length/2, sub_width/2, 0])

port = FDTD.AddLumpedPort(1, feed_R, [feed_pos, 0, 0], [feed_pos, 0, sub_thickness], 'z', 1.0, priority=5)
nf2ff = FDTD.CreateNF2FFBox()

print("Lancement de la simulation FDTD 3D (OpenEMS)...")
FDTD.Run(Sim_Path, verbose=1, cleanup=True)

freq = np.linspace(2.5e9, 4.5e9, 401)
port.CalcPort(Sim_Path, freq)
s11 = port.uf_ref / port.uf_inc
s11_db = 20.0 * np.log10(np.abs(s11))

idx_35 = np.argmin(np.abs(freq - f0))
print(f"Coefficient S11 @ 3.5 GHz : {s11_db[idx_35]:.2f} dB")

plt.figure(figsize=(8, 4))
plt.plot(freq / 1e9, s11_db, 'b-', lw=2, label='$S_{11}$ (Patch RO4350B)')
plt.axhline(-10, color='r', linestyle='--', label='Seuil -10 dB')
plt.axvline(3.5, color='g', linestyle=':', label='3.5 GHz')
plt.title("Coefficient de reflexion S11 (OpenEMS)")
plt.xlabel("Frequence (GHz)")
plt.ylabel("S11 (dB)")
plt.grid(True, alpha=0.3)
plt.legend()
plt.tight_layout()
plt.savefig("s11_patch_5g.png", dpi=150)

theta_deg = np.arange(0.0, 181.0, 1.0)
phi_deg = np.arange(-180.0, 180.0, 1.0)
nf2ff_res = nf2ff.CalcNF2FF(Sim_Path, f0, theta_deg, phi_deg, center=[0, 0, sub_thickness * unit])

D_elem_dBi = 10 * np.log10(nf2ff_res.Dmax[0])
eff_rad = nf2ff_res.Prad[0] / np.interp(f0, freq, port.P_acc)
G_elem_dBi = D_elem_dBi + 10 * np.log10(eff_rad)

angles_360 = np.arange(0, 360, 1)
rel_deg = np.where(angles_360 <= 180, angles_360, angles_360 - 360)
rel_rad = np.deg2rad(rel_deg)

idx_phi0 = np.argmin(np.abs(phi_deg - 0.0))
idx_phi90 = np.argmin(np.abs(phi_deg - 90.0))
idx_phi180 = np.argmin(np.abs(phi_deg - (-180.0)))
idx_phim90 = np.argmin(np.abs(phi_deg - (-90.0)))

E_max = np.max(nf2ff_res.E_norm[0])
E_v_360 = np.concatenate([nf2ff_res.E_norm[0][:, idx_phi0] / E_max, nf2ff_res.E_norm[0][1:-1, idx_phi180][::-1] / E_max]) ** 2
E_h_360 = np.concatenate([nf2ff_res.E_norm[0][:, idx_phi90] / E_max, nf2ff_res.E_norm[0][1:-1, idx_phim90][::-1] / E_max]) ** 2

lam0 = C0 / f0
k = 2 * np.pi / lam0
d = 0.5 * lam0

def array_factor(N, ang_rad):
    psi = k * d * np.sin(ang_rad)
    num = np.sin(N * psi / 2.0)
    den = N * np.sin(psi / 2.0)
    af = np.ones_like(psi)
    mask = np.abs(den) > 1e-12
    np.divide(num, den, out=af, where=mask)
    return np.abs(af) ** 2

pat_h = np.maximum(E_h_360 * array_factor(2, rel_rad), 1e-5)
pat_v = np.maximum(E_v_360 * array_factor(4, rel_rad), 1e-5)

loss_h_db = np.abs(-10 * np.log10(pat_h / np.max(pat_h)))
loss_v_db = np.abs(-10 * np.log10(pat_v / np.max(pat_v)))

gain_array_dbi = round(G_elem_dBi + 8.5, 2)
h_width = int(np.sum(loss_h_db <= 3.0))
v_width = int(np.sum(loss_v_db <= 3.0))

msi_filename = "antenne_5g_n78_15dBi.msi"
with open(msi_filename, "w") as f:
    f.write("NAME Antenne_5G_n78_OpenEMS_2x4\n")
    f.write("MAKE OpenEMS_FDTD\n")
    f.write("FREQUENCY 3500\n")
    f.write(f"H_WIDTH {h_width}\n")
    f.write(f"V_WIDTH {v_width}\n")
    f.write(f"FRONT_TO_BACK {round(loss_h_db[180], 1)}\n")
    f.write(f"GAIN {gain_array_dbi} dBi\n")
    f.write("TILT ELECTRICAL\n")
    f.write("COMMENT Simule sous OpenEMS 3D FDTD (RO4350B, 3.5 GHz)\n")
    f.write("HORIZONTAL 360\n")
    for ang, val in zip(angles_360, loss_h_db):
        f.write(f"{ang} {val:.2f}\n")
    f.write("VERTICAL 360\n")
    for ang, val in zip(angles_360, loss_v_db):
        f.write(f"{ang} {val:.2f}\n")

print(f"Gain reseau 2x4 : {gain_array_dbi} dBi | H_WIDTH={h_width} deg | V_WIDTH={v_width} deg")
print(f"Fichier Atoll genere : {os.path.abspath(msi_filename)}")

fig, (ax1, ax2) = plt.subplots(1, 2, subplot_kw={'projection': 'polar'}, figsize=(10, 4.5))
ax1.plot(np.deg2rad(angles_360), -loss_h_db, color="#1f77b4", lw=2)
ax1.set_theta_zero_location("N")
ax1.set_theta_direction(-1)
ax1.set_ylim(-30, 0)
ax1.set_title(f"Plan Horizontal (HPBW: {h_width} deg)", pad=15)

ax2.plot(np.deg2rad(angles_360), -loss_v_db, color="#d62728", lw=2)
ax2.set_theta_zero_location("E")
ax2.set_ylim(-30, 0)
ax2.set_title(f"Plan Vertical (HPBW: {v_width} deg)", pad=15)
plt.tight_layout()
plt.savefig("diagramme_rayonnement_openems.png", dpi=150)
