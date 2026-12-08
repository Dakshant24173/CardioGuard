"""Plot in header lead order without modifying raw values."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

def plot(signal, record, output, lead=None):
    if signal.ndim != 2 or signal.shape[1] != len(record.sig_name):
        raise ValueError("Signal and header dimensions differ")
    indices = [record.sig_name.index(lead)] if lead else list(range(signal.shape[1]))
    fig, axes = plt.subplots(len(indices), 1, figsize=(13, max(3, len(indices)*1.3)), squeeze=False)
    for ax, i in zip(axes.flat, indices):
        ax.plot(np.arange(len(signal))/record.fs, signal[:, i], linewidth=.6)
        ax.set_ylabel(f"{record.sig_name[i]} ({record.units[i]})")
    axes[-1,0].set_xlabel("Time (seconds)")
    fig.suptitle(f"{record.record_name}; {record.fs} Hz; raw signal")
    fig.tight_layout()
    fig.savefig(output, dpi=120)
    plt.close(fig)
