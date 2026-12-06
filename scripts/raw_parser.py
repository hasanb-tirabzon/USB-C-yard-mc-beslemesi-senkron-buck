"""
Pure NumPy LTspice .raw and .log parser supporting multi-step runs,
UTF-16LE / UTF-8 headers, float64/float32 binary payloads, and .meas tables.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Tuple, Any
import numpy as np


def _decode_header(raw_bytes: bytes) -> Tuple[str, int]:
    """Find 'Binary:' marker and decode header text (UTF-16LE or UTF-8)."""
    # Try UTF-16LE marker first: b'B\x00i\x00n\x00a\x00r\x00y\x00:\x00\n\x00'
    marker_u16 = "Binary:\n".encode("utf-16-le")
    idx = raw_bytes.find(marker_u16)
    if idx != -1:
        header = raw_bytes[: idx + len(marker_u16)].decode("utf-16-le", errors="replace")
        return header, idx + len(marker_u16)

    marker_u16_crlf = "Binary:\r\n".encode("utf-16-le")
    idx = raw_bytes.find(marker_u16_crlf)
    if idx != -1:
        header = raw_bytes[: idx + len(marker_u16_crlf)].decode("utf-16-le", errors="replace")
        return header, idx + len(marker_u16_crlf)

    # Try UTF-8 / ASCII
    for m in (b"Binary:\n", b"Binary:\r\n"):
        idx = raw_bytes.find(m)
        if idx != -1:
            header = raw_bytes[: idx + len(m)].decode("utf-8", errors="replace")
            return header, idx + len(m)

    raise ValueError("Could not locate 'Binary:' marker in LTspice .raw file")


def parse_raw(raw_path: str | Path) -> Tuple[List[Dict[str, np.ndarray]], List[str]]:
    """
    Parse an LTspice binary .raw file into a list of step dictionaries.
    Each step dict maps lowercase variable name -> 1D numpy float64 array.
    """
    raw_bytes = Path(raw_path).read_bytes()
    header, data_offset = _decode_header(raw_bytes)
    lines = [ln.strip() for ln in header.replace("\r\n", "\n").split("\n") if ln.strip()]

    n_vars = 0
    n_pts = 0
    flags = ""
    var_names: List[str] = []
    in_vars = False

    for ln in lines:
        if ln.startswith("Flags:"):
            flags = ln.split(":", 1)[1].strip().lower()
        elif ln.startswith("No. Variables:"):
            n_vars = int(ln.split(":", 1)[1].strip())
        elif ln.startswith("No. Points:"):
            n_pts = int(ln.split(":", 1)[1].strip())
        elif ln.startswith("Variables:"):
            in_vars = True
        elif ln.startswith("Binary:"):
            in_vars = False
        elif in_vars:
            parts = ln.split()
            if len(parts) >= 2:
                var_names.append(parts[1])

    if len(var_names) != n_vars:
        raise ValueError(f"Expected {n_vars} variables, parsed {len(var_names)}")

    is_double = "double" in flags
    payload = raw_bytes[data_offset:]

    if is_double:
        row_dtype = np.dtype([(name, "<f8") for name in var_names])
    else:
        # In standard LTspice transient .raw, var 0 (time) is float64, others float32
        fields = [(var_names[0], "<f8")] + [(name, "<f4") for name in var_names[1:]]
        row_dtype = np.dtype(fields)

    expected_bytes = n_pts * row_dtype.itemsize
    if len(payload) < expected_bytes:
        # Fallback: try all float64 if itemsize mismatches
        alt_dtype = np.dtype([(name, "<f8") for name in var_names])
        if len(payload) >= n_pts * alt_dtype.itemsize:
            row_dtype = alt_dtype
            expected_bytes = n_pts * row_dtype.itemsize
        else:
            raise ValueError(
                f"Payload truncated: {len(payload)} < {expected_bytes} for {n_pts} pts"
            )

    arr = np.frombuffer(payload[:expected_bytes], dtype=row_dtype)
    time_arr = np.abs(arr[var_names[0]].astype(np.float64))

    # Split multi-step runs where time jumps backward
    diffs = np.diff(time_arr)
    split_indices = np.where(diffs < 0)[0] + 1
    bounds = [0] + split_indices.tolist() + [len(time_arr)]

    steps: List[Dict[str, np.ndarray]] = []
    for s, e in zip(bounds[:-1], bounds[1:]):
        step_dict: Dict[str, np.ndarray] = {}
        for idx_v, vname in enumerate(var_names):
            vals = arr[vname][s:e].astype(np.float64)
            if idx_v == 0:
                vals = np.abs(vals)
            step_dict[vname.lower()] = vals
        steps.append(step_dict)

    return steps, var_names


def parse_log(log_path: str | Path) -> Dict[str, Any]:
    """
    Parse LTspice .log file for errors, warnings, single-run .meas results,
    and .step .meas tables.
    """
    text = Path(log_path).read_text(encoding="utf-8", errors="replace")
    # Also handle UTF-16 if LTspice ever writes UTF-16 log
    if "\x00" in text[:200]:
        text = Path(log_path).read_bytes().decode("utf-16-le", errors="replace")

    lines = text.splitlines()
    errors: List[str] = []
    single_meas: Dict[str, float] = {}
    step_meas: Dict[str, List[Dict[str, float]]] = {}
    step_values: List[str] = []

    i = 0
    while i < len(lines):
        ln = lines[i].strip()
        if ln.startswith("Fatal Error:") or "Error on line" in ln or "could not open" in ln.lower():
            errors.append(ln)
        if ln.startswith(".step "):
            step_values.append(ln)

        # Table header for stepped .meas: "Measurement: <name>"
        m_hdr = re.match(r"^Measurement:\s+(\S+)", ln)
        if m_hdr:
            m_name = m_hdr.group(1)
            rows: List[Dict[str, float]] = []
            i += 1
            # Next line is column headers like: "step  vo_avg  FROM  TO"
            col_line = lines[i].strip() if i < len(lines) else ""
            cols = col_line.split()
            i += 1
            while i < len(lines):
                rline = lines[i].strip()
                if not rline:
                    break
                parts = rline.split()
                try:
                    step_idx = int(parts[0])
                    val = float(parts[1])
                    rows.append({"step": step_idx, "value": val})
                except (ValueError, IndexError):
                    break
                i += 1
            step_meas[m_name] = rows
            continue

        # Single-run .meas: either "... AT <val>" (WHEN) or "...=<val>" (AVG/MAX/MIN/PARAM)
        m_at = re.match(r"^([A-Za-z0-9_]+):\s+.*?\bAT\s+([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)", ln)
        if m_at:
            single_meas[m_at.group(1)] = float(m_at.group(2))
        else:
            m_single = re.match(r"^([A-Za-z0-9_]+):\s+.*?=\s*([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)", ln)
            if m_single:
                single_meas[m_single.group(1)] = float(m_single.group(2))

        i += 1

    return {
        "errors": errors,
        "steps": step_values,
        "single_meas": single_meas,
        "step_meas": step_meas,
    }
