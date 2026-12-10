"""
Generate crisp vector PDF figures for ELEN0445 Lecture 6:
"Inverters (VSC), Synchronization & Grid-Following Control"

All figures use the ULiège / trigon Beamer color palette and are saved in
slides/6_inverters_and_gfl_control/images/generated/.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
from scipy import signal
import matplotlib as mpl
import matplotlib.pyplot as plt

T_TEAL = "#00707F"
T_TEAL_L = "#5FA4B0"
T_ORANGE = "#F07F3C"
T_AMBER = "#F8AA00"
T_RED = "#D12239"
T_DARK = "#232931"
T_BG_WARM = "#F3F4F6"

OUT_DIR = Path(__file__).resolve().parent / "images" / "generated"


def setup_style() -> None:
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Helvetica", "Arial"],
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "axes.edgecolor": T_DARK,
        "axes.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linestyle": "--",
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 8.5,
        "legend.framealpha": 0.92,
        "legend.edgecolor": "#D1D5DB",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.06,
    })


def save_fig(fig: plt.Figure, name: str) -> None:
    path = OUT_DIR / f"{name}.pdf"
    fig.savefig(path)
    plt.close(fig)


def compute_fft(sig: np.ndarray, fs: float, f1: float = 50.0, max_h: int = 45):
    """Exact integer-cycle DFT returning harmonic orders h and peak amplitudes."""
    n = len(sig)
    spec = np.fft.rfft(sig) * (2.0 / n)
    spec[0] /= 2.0
    freqs = np.fft.rfftfreq(n, d=1.0 / fs)
    orders = np.arange(0, max_h + 1)
    amps = np.zeros_like(orders, dtype=float)
    for idx, h in enumerate(orders):
        target_f = h * f1
        bin_idx = int(round(target_f / (fs / n)))
        if bin_idx < len(spec):
            amps[idx] = np.abs(spec[bin_idx])
    return orders, amps, freqs, np.abs(spec)


def compute_thd_f(sig: np.ndarray, fs: float, f1: float = 50.0) -> float:
    """Compute IEEE/IEC THD-F (%) using exact fundamental RMS vs total AC RMS."""
    n = len(sig)
    spec = np.fft.rfft(sig) * (2.0 / n)
    bin_1 = int(round(f1 / (fs / n)))
    v1_rms = np.abs(spec[bin_1]) / np.sqrt(2.0)
    ac_rms = np.sqrt(np.mean((sig - np.mean(sig)) ** 2))
    if v1_rms < 1e-12:
        return 0.0
    return 100.0 * np.sqrt(max(0.0, ac_rms**2 - v1_rms**2)) / v1_rms


def apply_lc_filter(
    v_sw: np.ndarray, fs: float, f_res: float = 1200.0, zeta: float = 0.25
) -> np.ndarray:
    """Apply a damped 2nd-order LC low-pass filter to switching waveform v_sw."""
    wn = 2.0 * np.pi * f_res
    sys = signal.TransferFunction([wn**2], [1.0, 2.0 * zeta * wn, wn**2])
    tiles = 4
    v_rep = np.tile(v_sw, tiles)
    t_rep = np.arange(len(v_rep)) / fs
    _, y_rep, _ = signal.lsim(sys, U=v_rep, T=t_rep)
    return y_rep[-len(v_sw):]


def make_inverters_1ph_waveforms() -> None:
    f1 = 50.0
    fs = 1_000_000.0
    T = 1.0 / f1
    t = np.arange(0, T, 1.0 / fs)
    wt = 2.0 * np.pi * f1 * t
    v_dc = 400.0

    v_sq = v_dc * np.where(np.sin(wt) >= 0, 1.0, -1.0)

    alpha = np.deg2rad(30.0)
    v_qsq = np.zeros_like(t)
    v_qsq[(wt >= alpha) & (wt <= np.pi - alpha)] = v_dc
    v_qsq[(wt >= np.pi + alpha) & (wt <= 2 * np.pi - alpha)] = -v_dc

    f_sw = 1500.0
    ma = 0.85
    tri = signal.sawtooth(2.0 * np.pi * f_sw * t, width=0.5)
    v_ref = ma * np.sin(wt)
    v_bip = v_dc * np.where(v_ref >= tri, 1.0, -1.0)

    sA = (v_ref >= tri).astype(float)
    sB = (-v_ref >= tri).astype(float)
    v_uni = v_dc * (sA - sB)

    rows = [
        ("1. Square-Wave", v_sq, T_TEAL, None),
        (r"2. Quasi-Square ($\alpha=30^\circ$, no 3rd)", v_qsq, T_ORANGE, None),
        (r"3. Bipolar SPWM ($f_{\mathrm{sw}}=1.5\,\mathrm{kHz}$)", v_bip, T_RED, r"Sidebands at $f_{\mathrm{sw}}$"),
        (r"4. Unipolar SPWM ($f_{\mathrm{sw}}=1.5\,\mathrm{kHz}$)", v_uni, T_DARK, r"First sideband at $2f_{\mathrm{sw}}$"),
    ]

    fig, axes = plt.subplots(4, 2, figsize=(7.9, 5.1), gridspec_kw={"width_ratios": [1.35, 1.0]})
    t_ms = t * 1e3

    for idx, (label, sig, col, note) in enumerate(rows):
        ax_t = axes[idx, 0]
        ax_f = axes[idx, 1]

        orders, amps, _, _ = compute_fft(sig, fs=fs, f1=f1, max_h=66)
        v1_pk = amps[1]
        thd = compute_thd_f(sig, fs=fs, f1=f1)
        v1_fund = v1_pk * np.sin(wt)

        ax_t.plot(t_ms, sig, color=col, lw=1.1, alpha=0.9)
        ax_t.plot(t_ms, v1_fund, color=T_AMBER if col != T_ORANGE else T_TEAL, lw=1.6, ls="--", label=r"Fundamental $v_1$")
        ax_t.set_xlim(0, 20)
        ax_t.set_ylim(-460, 460)
        ax_t.set_ylabel("V")
        ax_t.set_title(label, loc="left", fontsize=9.5, pad=3)
        if idx == 0:
            ax_t.legend(loc="upper right", fontsize=7.5)

        norm_amps = 100.0 * amps / v_dc
        bar_cols = [T_ORANGE if h == 1 else col for h in orders[1:]]
        ax_f.bar(orders[1:], norm_amps[1:], width=0.8, color=bar_cols, alpha=0.88)
        ax_f.set_xlim(0, 67)
        ax_f.set_ylim(0, 138)
        ax_f.set_ylabel(r"$\% V_{\mathrm{dc}}$")
        ax_f.text(0.97, 0.86, f"THD-F = {thd:.1f}%\n$V_{{1,\\mathrm{{pk}}}}/V_{{dc}}={v1_pk/v_dc:.2f}$",
                  transform=ax_f.transAxes, ha="right", va="top", fontsize=8,
                  bbox=dict(boxstyle="round,pad=0.25", fc=T_BG_WARM, ec="#D1D5DB"))
        if note:
            ax_f.text(0.06, 0.88, note, transform=ax_f.transAxes, ha="left", va="top",
                      fontsize=7.4, color=col, fontweight="bold")

    axes[3, 0].set_xlabel("Time (ms)")
    axes[3, 1].set_xlabel("Harmonic Order $h = f / f_1$")
    fig.tight_layout(h_pad=0.6)
    save_fig(fig, "inverters_1ph_waveforms")


def make_inverters_3ph_and_filter() -> None:
    f1 = 50.0
    fs = 1_000_000.0
    T = 1.0 / f1
    t = np.arange(0, T, 1.0 / fs)
    wt = 2.0 * np.pi * f1 * t
    v_dc = 600.0

    sa = np.where(np.sin(wt) >= 0, 1.0, 0.0)
    sb = np.where(np.sin(wt - 2 * np.pi / 3) >= 0, 1.0, 0.0)
    sc = np.where(np.sin(wt + 2 * np.pi / 3) >= 0, 1.0, 0.0)
    v_ab = v_dc * (sa - sb)
    v_an = (v_dc / 3.0) * (2.0 * sa - sb - sc)
    thd_6s = compute_thd_f(v_ab, fs=fs, f1=f1)

    ma_spwm = 1.0
    va_spwm = ma_spwm * np.sin(wt)
    ma_sv = 2.0 / np.sqrt(3.0)
    va = ma_sv * np.sin(wt)
    vb = ma_sv * np.sin(wt - 2 * np.pi / 3)
    vc = ma_sv * np.sin(wt + 2 * np.pi / 3)
    v_cm = -0.5 * (np.maximum(np.maximum(va, vb), vc) + np.minimum(np.minimum(va, vb), vc))
    va_svpwm = va + v_cm

    f_sw = 10_000.0
    ma_filt = 230.0 * np.sqrt(2.0) / 400.0
    tri = signal.sawtooth(2.0 * np.pi * f_sw * t, width=0.5)
    v_ref = ma_filt * np.sin(wt)
    v_pwm = 400.0 * ((v_ref >= tri).astype(float) - (-v_ref >= tri).astype(float))
    v_filt = apply_lc_filter(v_pwm, fs=fs, f_res=1200.0, zeta=0.35)
    thd_raw = compute_thd_f(v_pwm, fs=fs, f1=f1)
    thd_filt = compute_thd_f(v_filt, fs=fs, f1=f1)

    fig, axes = plt.subplots(1, 3, figsize=(10.2, 2.7))
    t_ms = t * 1e3

    axes[0].step(t_ms, v_ab, where="post", color=T_TEAL, lw=1.8, label=r"$v_{ab}$ (line-line)")
    axes[0].step(t_ms, v_an, where="post", color=T_ORANGE, lw=1.6, ls="--", label=r"$v_{an}$ (6-step phase)")
    axes[0].set_title(f"(a) $3\\phi$ 6-Step (THD={thd_6s:.1f}%)", fontsize=9.8)
    axes[0].set_xlabel("Time (ms)")
    axes[0].set_ylabel("Voltage (V)")
    axes[0].set_xlim(0, 20)
    axes[0].set_ylim(-680, 680)
    axes[0].legend(loc="lower left", fontsize=7.6)

    axes[1].plot(t_ms, va_spwm, color=T_TEAL, lw=1.8, label=r"SPWM ($m_a=1.00$)")
    axes[1].plot(t_ms, va_svpwm, color=T_ORANGE, lw=2.0, label=r"SVPWM ($m_a=1.155$)")
    axes[1].plot(t_ms, va, color=T_RED, lw=1.2, ls=":", label=r"Fundamental ($+15.5\%$)")
    axes[1].axhline(1.0, color=T_DARK, lw=0.9, ls="--")
    axes[1].axhline(-1.0, color=T_DARK, lw=0.9, ls="--")
    axes[1].set_title("(b) SVPWM Zero-Sequence Injection", fontsize=9.8)
    axes[1].set_xlabel("Time (ms)")
    axes[1].set_ylabel("Modulation Reference")
    axes[1].set_xlim(0, 20)
    axes[1].set_ylim(-1.35, 1.35)
    axes[1].legend(loc="lower left", fontsize=7.4)

    axes[2].plot(t_ms, v_pwm, color=T_TEAL_L, lw=0.45, alpha=0.55, label=f"Unipolar PWM ({thd_raw:.0f}%)")
    axes[2].plot(t_ms, v_filt, color=T_TEAL, lw=2.2, label=f"After $LC$ filter ({thd_filt:.1f}%)")
    axes[2].set_title("(c) $LC$ Filter ($f_{\\mathrm{res}}=1.2\\,\\mathrm{kHz}$)", fontsize=9.8)
    axes[2].set_xlabel("Time (ms)")
    axes[2].set_ylabel("Output Voltage (V)")
    axes[2].set_xlim(0, 20)
    axes[2].set_ylim(-450, 450)
    axes[2].legend(loc="upper right", fontsize=7.6)

    fig.tight_layout()
    save_fig(fig, "inverters_3ph_and_filter")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    setup_style()

    generators = [
        ("inverters_1ph_waveforms", make_inverters_1ph_waveforms),
        ("inverters_3ph_and_filter", make_inverters_3ph_and_filter),
    ]

    for label, fn in generators:
        print(f"Generating {label}...")
        fn()

    pdfs = sorted(OUT_DIR.glob("*.pdf"))
    print(f"Done: {len(pdfs)} PDFs written to {OUT_DIR}")


if __name__ == "__main__":
    main()
