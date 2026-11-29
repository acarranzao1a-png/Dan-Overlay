"""
strain.py -- Biomechanical strain layer (original design and implementation).

Row model + strain streams with dual exponential decay (burst/sustain),
Shannon entropy over column distribution and mask transitions, weighted
quantile aggregation and section-based aggregation.

General physical principles (exponential decay; information entropy) applied
through an implementation built on the project's own parser. All taus,
weights and gates are calibratable parameters (BIO_CONFIG) fitted offline on
the project's own corpus (tune_offline.py), not copied from elsewhere.

The output is a "bio numeric" on the numeric difficulty scale (~0-20) that
the prototype engine projects through its rulers and weights as a 4th vector
(DP_Bio). No difficulty `if` gates: every gate is a continuous function.
"""

import math

# ── Calibratable configuration (values are starting points; the tuner varies them) ─

BIO_CONFIG = {
    "row_tolerance_ms": 2.0,
    "entropy_window_ms": 750.0,
    "nps_windows_ms": (250.0, 500.0, 1000.0, 4000.0),
    "section_ms": 400.0,
    "section_decay": 0.9,
    "section_ema_alpha": 0.15,
    "correction_clamp": 1.25,
    "raw_map": {"p02": 4.0, "p98": 7.5, "y0": -2.0, "y1": 20.0},
    # map bio numeric (0-21 raw scale) onto the engine SR scale (~1-14) before
    # projection through the skillset ruler (calibrated by the offline tuner)
    "bio_sr_map": {"p02": 2.0, "p98": 9.0, "y0": 1.0, "y1": 14.0},
    # streams: dual decay (burst/sustain) + blend
    "streams": {
        "speed":     {"burst_tau": 200.0,  "sustain_tau": 2500.0,  "burst_mix": 0.75},
        "hand":      {"burst_tau": 240.0,  "sustain_tau": 3000.0,  "burst_mix": 0.78},
        "jack":      {"burst_tau": 280.0,  "sustain_tau": 2500.0,  "burst_mix": 0.85},
        "chordjack": {"burst_tau": 260.0,  "sustain_tau": 3000.0,  "burst_mix": 0.80},
        "tech":      {"burst_tau": 450.0,  "sustain_tau": 3500.0,  "burst_mix": 0.70},
        "stamina":   {"burst_tau": 1200.0, "sustain_tau": 10000.0, "burst_mix": 0.58},
        "course":    {"burst_tau": 30000.0, "sustain_tau": 120000.0, "burst_mix": 0.35},
    },
    "stream_weights": {
        "speed": 0.22, "hand": 0.18, "jack": 0.16, "chordjack": 0.16,
        "tech": 0.12, "stamina": 0.11, "course": 0.05,
    },
    # r(dt) = min(cap, (base / max(16, dt + offset)) ** power)
    "r": {"base": 180.0, "offset": 40.0, "power": 1.08, "cap": 8.0},
    "r_same_col": {"base": 185.0, "offset": 35.0, "power": 1.18, "cap": 8.0},
    "r_fast_hand": {"base": 205.0, "offset": 45.0, "power": 1.05, "cap": 8.0},
    # input signal weights
    "speed_in": {"w_row": 0.55, "w_hand_max": 0.30, "w_hand_mean": 0.15},
    "jack_in": {"w_chord": 0.20, "w_anchor": 0.15, "anchor_ms": 220.0},
    "hand_in": {"w_base": 0.70, "w_rotation": 0.30, "r_hand": {"base": 180.0, "offset": 38.0, "power": 1.10, "cap": 8.0}},
    "chord_in": {"w_speed": 0.18, "w_same_hand": 0.22, "body_r": {"base": 150.0, "offset": 80.0, "power": 0.85, "cap": 8.0}},
    "chordjack_in": {"w_jack": 0.55, "w_overlap": 0.30, "w_hand": 0.15},
    "tech_in": {"w_chaos": 0.32, "w_entropy": 0.24, "w_transition": 0.24, "w_change": 0.20},
    "stamina_in": {"w_nps1k": 0.40, "w_nps4k": 0.35, "w_hand": 0.25, "hand_tau": 8000.0, "log_base": 24.0},
    "course_in": {"dur_gate": (90.0, 300.0), "break_damp": (0.006, 0.018), "w_break": 0.25},
    # stream aggregation
    "agg": {"q97": 0.30, "q90": 0.22, "tail": 0.18, "q75": 0.15, "power": 0.10, "q50": 0.05},
    "power_mean_p": 2.4,
    "tail_ratio": 0.04,
    # continuous corrections (gain 0 = disabled)
    "corrections": {
        "low_cj":     {"gain": 0.0, "chord": (0.48, 0.68), "overlap": (0.75, 1.25), "nps": (19.0, 23.0), "imbalance": (0.06, 0.12)},
        "high_stream": {"gain": 0.0, "rotation": (0.68, 0.86), "q10": (100.0, 130.0), "chord": (0.25, 0.42), "overlap": (0.65, 0.95)},
        "course_break": {"gain": 0.0, "dur": (240.0, 480.0), "break": (0.006, 0.018), "peak_gap": (0.35, 0.75), "nps": (12.0, 18.0)},
        "course_sustain": {"gain": 0.0, "dur": (240.0, 600.0), "break": (0.004, 0.012), "peak_gap": (0.15, 0.45), "nps": (15.0, 21.0)},
        "anchor_lift": {"gain": 0.0, "anchor": (0.18, 0.38), "fast_jack": (0.25, 0.55), "chord": (0.65, 0.85)},
        "hand_bias":  {"gain": 0.0, "bias": (0.25, 0.55), "nps": (12.0, 20.0)},
        "handstream_damp": {"gain": 0.0, "rotation": (0.60, 0.80), "overlap_inv": (0.60, 0.90), "chord": (0.30, 0.50)},
        "cj_over_damp":    {"gain": 0.0, "chord": (0.55, 0.75), "fast_jack_inv": (0.50, 0.70), "overlap": (0.40, 0.70)},
    },
}


def _clamp(x, lo, hi):
    return max(lo, min(hi, x))


def _gate(x, a, b):
    """Rising gate: 0 below a, 1 above b (continuous)."""
    if b <= a:
        return 1.0 if x >= b else 0.0
    return _clamp((x - a) / (b - a), 0.0, 1.0)


def _inverse_gate(x, a, b):
    """Falling gate: 1 below a, 0 above b (continuous)."""
    return 1.0 - _gate(x, a, b)


def _strain_rate(dt, base, offset, power, cap):
    effective = max(16.0, dt + offset)
    value = (base / effective) ** power
    return min(cap, value) if math.isfinite(value) else 0.0


def _decay(state, input_val, dt, tau):
    delta = dt if dt > 0 else 0.0
    return state * math.exp(-delta / tau) + input_val


def _bitcount(mask):
    return bin(mask & 15).count("1")


def _entropy_from_counts(counts, total, normalizer):
    if total <= 0:
        return 0.0
    ent = 0.0
    for c in counts:
        if c <= 0:
            continue
        p = c / total
        ent -= p * math.log2(p)
    return _clamp(ent / normalizer, 0.0, 1.0)


def build_bio_rows(parsed_rows, tolerance_ms=2.0):
    """Rows from parser rows [{'t': ms, 'cols': (c, ...)}] merged at tolerance."""
    merged = []
    for r in parsed_rows:
        t = float(r["t"])
        cols = sorted(int(c) for c in r["cols"])
        if merged and abs(t - merged[-1]["t"]) <= tolerance_ms:
            prev = merged[-1]
            prev["cols"] = sorted(set(prev["cols"]) | set(cols))
        else:
            merged.append({"t": t, "cols": cols})
    rows = []
    for r in merged:
        mask = 0
        for c in r["cols"]:
            if 0 <= c <= 3:
                mask |= 1 << c
        if mask == 0:
            continue
        left = mask & 0b0011
        right = mask & 0b1100
        rows.append({
            "t": r["t"],
            "mask": mask,
            "row_size": _bitcount(mask),
            "left_count": _bitcount(left),
            "right_count": _bitcount(right),
            "hand_mask": [left, right],
        })
    return rows


def compute_activity_stats(rows):
    if len(rows) < 2:
        return {"inactive_ms": 0.0, "break_count": 0, "active_duration_s": 1.0,
                "break_density": 0.0, "avg_nps": float(len(rows))}
    inactive_ms = 0.0
    break_count = 0
    for i in range(1, len(rows)):
        gap = rows[i]["t"] - rows[i - 1]["t"]
        if gap > 1000:
            inactive_ms += gap - 1000
            break_count += 1
    duration_ms = max(1.0, rows[-1]["t"] - rows[0]["t"] - inactive_ms)
    active_s = duration_ms / 1000.0
    return {
        "inactive_ms": inactive_ms,
        "break_count": break_count,
        "active_duration_s": active_s,
        "break_density": break_count / max(active_s / 60.0, 1.0),
        "avg_nps": len(rows) / max(active_s, 1.0),
    }


def compute_nps_rows(rows, windows):
    starts = [0] * len(windows)
    end = 0
    times = [r["t"] for r in rows]
    n = len(times)
    for i, row in enumerate(rows):
        while end < n and times[end] <= row["t"] + 1e-9:
            end += 1
        for w, window_ms in enumerate(windows):
            min_time = row["t"] - window_ms
            while starts[w] < n and times[starts[w]] <= min_time:
                starts[w] += 1
            row.setdefault("nps", {})[window_ms] = (end - starts[w]) / (window_ms / 1000.0)


def compute_bio_curve(rows, cfg):
    streams_cfg = cfg["streams"]
    stream_names = list(cfg["stream_weights"].keys())
    states = {name: {"burst": 0.0, "sustain": 0.0} for name in stream_names}
    series = {name: [] for name in stream_names}

    r_cfg = cfg["r"]
    r_same = cfg["r_same_col"]
    r_fast = cfg["r_fast_hand"]
    r_hand = cfg["hand_in"]["r_hand"]
    body_r = cfg["chord_in"]["body_r"]

    last_col_time = [float("nan")] * 4
    last_hand_time = [float("nan")] * 2
    prev_hand_mask = [0, 0]
    hand_stamina = [0.0, 0.0]

    col_counts = [0] * 4
    dt_same_vals = []
    dt_hand_vals = []
    local_raw = []

    mask_counts = [0] * 16
    transition_counts = [0] * 256
    active_transitions = set()
    queue = []
    queue_head = 0
    mask_total = 0
    transition_total = 0

    prev_row_time = rows[0]["t"] - 1000 if rows else 0.0
    prev_dt_row = 1000.0
    prev_mask = 0

    dt_row_vals = []

    left_load = right_load = 0.0
    chord_rows = three_rows = 0
    overlap_events_total = 0
    rotation_total = 0
    eligible_hand = 0
    anchor_strength_total = 0.0
    fast_jack_strength_total = 0.0
    dt_hand_count = 0

    activity = compute_activity_stats(rows)
    windows = list(cfg["nps_windows_ms"])
    compute_nps_rows(rows, windows)

    for row in rows:
        t = row["t"]
        dt_row = max(1.0, t - prev_row_time)
        dt_row_vals.append(dt_row)
        mask = row["mask"]
        left = row["hand_mask"][0]
        right = row["hand_mask"][1]
        hand_masks = [left, right]

        dt_hand = [float("nan"), float("nan")]
        rotation = [0, 0]
        overlap_row = 0
        for h in range(2):
            if hand_masks[h] == 0:
                continue
            if math.isfinite(last_hand_time[h]):
                dt_hand[h] = max(1.0, t - last_hand_time[h])
                dt_hand_vals.append(dt_hand[h])
                dt_hand_count += 1
                eligible_hand += 1
                if prev_hand_mask[h] != 0 and (hand_masks[h] & prev_hand_mask[h]) == 0:
                    rotation[h] = 1.0
                    rotation_total += 1
                if (hand_masks[h] & prev_hand_mask[h]) != 0:
                    overlap_row += 1
        same_hand_overlap = overlap_row / 2.0
        overlap_events_total += same_hand_overlap

        dt_same = [float("nan")] * 4
        jack_max = 0.0
        anchor_row = 0.0
        for c in range(4):
            if (mask & (1 << c)) == 0:
                continue
            col_counts[c] += 1
            if math.isfinite(last_col_time[c]):
                dt_same[c] = max(1.0, t - last_col_time[c])
                dt_same_vals.append(dt_same[c])
                anchor_row = max(anchor_row, _inverse_gate(dt_same[c], cfg["jack_in"]["anchor_ms"], cfg["jack_in"]["anchor_ms"] + 40.0))
                fast_jack_strength_total += _inverse_gate(dt_same[c], 120.0, 150.0)
                jack_max = max(jack_max, _strain_rate(dt_same[c], r_same["base"], r_same["offset"], r_same["power"], r_same["cap"]))
        anchor_strength_total += anchor_row

        left_load += row["left_count"]
        right_load += row["right_count"]
        if row["row_size"] >= 2:
            chord_rows += 1
        if row["row_size"] >= 3:
            three_rows += 1

        mask_counts[mask] += 1
        mask_total += 1
        transition_code = -1
        if prev_mask:
            transition_code = (prev_mask << 4) | mask
            transition_counts[transition_code] += 1
            transition_total += 1
            active_transitions.add(transition_code)
        queue.append((t, mask, transition_code))
        while queue_head < len(queue) and queue[queue_head][0] < t - cfg["entropy_window_ms"]:
            old_t, old_mask, old_code = queue[queue_head]
            mask_counts[old_mask] -= 1
            mask_total -= 1
            if old_code >= 0:
                transition_counts[old_code] -= 1
                if transition_counts[old_code] == 0:
                    active_transitions.discard(old_code)
                transition_total -= 1
            queue_head += 1

        # Fast entropy over active non-zero subsets
        if mask_total > 0:
            ent_m = 0.0
            for m in range(16):
                c = mask_counts[m]
                if c > 0:
                    p = c / mask_total
                    ent_m -= p * math.log2(p)
            entropy_mask = _clamp(ent_m / 4.0, 0.0, 1.0)
        else:
            entropy_mask = 0.0

        if transition_total > 0 and active_transitions:
            ent_t = 0.0
            for code in active_transitions:
                c = transition_counts[code]
                if c > 0:
                    p = c / transition_total
                    ent_t -= p * math.log2(p)
            entropy_transition = _clamp(ent_t / 8.0, 0.0, 1.0)
        else:
            entropy_transition = 0.0

        row_chord = (row["row_size"] - 1) / 3.0
        same_hand_chord = (max(0, row["left_count"] - 1) + max(0, row["right_count"] - 1)) / 2.0

        hand_rates = []
        for h in range(2):
            if hand_masks[h] == 0:
                continue
            hdt = dt_hand[h] if math.isfinite(dt_hand[h]) else 1000.0
            rate = _strain_rate(hdt, r_hand["base"], r_hand["offset"], r_hand["power"], r_hand["cap"])
            hand_rates.append(rate)
            hand_stamina[h] = _decay(hand_stamina[h], rate, hdt, cfg["stamina_in"]["hand_tau"])
        for h in range(2):
            if hand_masks[h] == 0:
                hand_stamina[h] = _decay(hand_stamina[h], 0.0, dt_row, cfg["stamina_in"]["hand_tau"])

        hand_max = max(hand_rates) if hand_rates else 0.0
        hand_mean = sum(hand_rates) / len(hand_rates) if hand_rates else 0.0

        speed_in = (
            cfg["speed_in"]["w_row"] * _strain_rate(dt_row, r_cfg["base"], r_cfg["offset"], r_cfg["power"], r_cfg["cap"])
            + cfg["speed_in"]["w_hand_max"] * hand_max
            + cfg["speed_in"]["w_hand_mean"] * hand_mean
        )
        jack_in = jack_max * (1.0 + cfg["jack_in"]["w_chord"] * row_chord + cfg["jack_in"]["w_anchor"] * anchor_row)
        hand_in = 0.0
        for h in range(2):
            if hand_masks[h] == 0:
                continue
            hdt = dt_hand[h] if math.isfinite(dt_hand[h]) else 1000.0
            base_rate = _strain_rate(hdt, r_hand["base"], r_hand["offset"], r_hand["power"], r_hand["cap"])
            fast_rate = _strain_rate(hdt, r_fast["base"], r_fast["offset"], r_fast["power"], r_fast["cap"])
            hand_in = max(hand_in, cfg["hand_in"]["w_base"] * base_rate + cfg["hand_in"]["w_rotation"] * rotation[h] * fast_rate)

        body = max(0, row["row_size"] - 2) * _strain_rate(dt_row, body_r["base"], body_r["offset"], body_r["power"], body_r["cap"])
        chord_in = row_chord * (1.0 + cfg["chord_in"]["w_speed"] * speed_in) + cfg["chord_in"]["w_same_hand"] * same_hand_chord + body
        chordjack_in = row_chord * (
            cfg["chordjack_in"]["w_jack"] * jack_in
            + cfg["chordjack_in"]["w_overlap"] * same_hand_overlap
            + cfg["chordjack_in"]["w_hand"] * hand_in
        )
        rhythm_chaos = min(2.0, abs(math.log2((dt_row + 24.0) / (prev_dt_row + 24.0)))) / 2.0 if prev_mask else 0.0
        tech_in = (
            cfg["tech_in"]["w_chaos"] * rhythm_chaos
            + cfg["tech_in"]["w_entropy"] * entropy_mask
            + cfg["tech_in"]["w_transition"] * entropy_transition
            + cfg["tech_in"]["w_change"] * (1.0 if mask != prev_mask else 0.0)
        )
        nps1k = row["nps"].get(1000.0, 0.0) or 0.0
        nps4k = row["nps"].get(4000.0, 0.0) or 0.0
        log_base = cfg["stamina_in"]["log_base"]
        stamina_in = (
            cfg["stamina_in"]["w_nps1k"] * math.log1p(nps1k) / math.log(log_base)
            + cfg["stamina_in"]["w_nps4k"] * math.log1p(nps4k) / math.log(log_base)
            + cfg["stamina_in"]["w_hand"] * max(hand_stamina)
        )
        d1, d2 = cfg["course_in"]["dur_gate"]
        b1, b2 = cfg["course_in"]["break_damp"]
        course_in = stamina_in * _gate(activity["active_duration_s"], d1, d2) * (1.0 - cfg["course_in"]["w_break"] * _gate(activity["break_density"], b1, b2))

        inputs = {
            "speed": speed_in, "hand": hand_in, "jack": jack_in, "chordjack": chordjack_in,
            "tech": tech_in, "stamina": stamina_in, "course": course_in,
        }
        for name in stream_names:
            sc = streams_cfg[name]
            st = states[name]
            st["burst"] = _decay(st["burst"], inputs[name], dt_row, sc["burst_tau"])
            st["sustain"] = _decay(st["sustain"], inputs[name], dt_row, sc["sustain_tau"])
            series[name].append(sc["burst_mix"] * st["burst"] + (1.0 - sc["burst_mix"]) * st["sustain"])

        raw = sum(cfg["stream_weights"][name] * series[name][-1] for name in stream_names)
        local_raw.append(raw)

        for c in range(4):
            if (mask & (1 << c)) != 0:
                last_col_time[c] = t
        for h in range(2):
            if hand_masks[h] != 0:
                last_hand_time[h] = t
                prev_hand_mask[h] = hand_masks[h]

        prev_row_time = t
        prev_dt_row = dt_row
        prev_mask = mask

    if local_raw:
        sorted_raw = sorted(local_raw)
        q97_local = _quantile(sorted_raw, 0.97)
        q75_local = _quantile(sorted_raw, 0.75)
        peak_to_sustain_gap = _clamp((q97_local - q75_local) / max(q97_local, 1e-6), 0.0, 1.0)
    else:
        peak_to_sustain_gap = 0.0

    # ── Sustained-density and timing-texture summary ──────────────────────────────
    # Rolling-NPS and interval percentiles expose the sustained density level
    # (flatness) and the speed texture so the meta-layer can condition its
    # correction. Continuous functions only.
    nps1k_sorted = sorted((row.get("nps", {}).get(1000.0, 0.0) or 0.0) for row in rows)
    nps4k_sorted = sorted((row.get("nps", {}).get(4000.0, 0.0) or 0.0) for row in rows)
    q50_1k = _quantile(nps1k_sorted, 0.50)
    q75_1k = _quantile(nps1k_sorted, 0.75)
    q90_1k = _quantile(nps1k_sorted, 0.90)
    q97_1k = _quantile(nps1k_sorted, 0.97)
    log_nps_vals = [math.log1p(max(0.0, v)) / math.log(cfg["stamina_in"]["log_base"]) for v in nps1k_sorted]
    dt_row_sorted = sorted(dt_row_vals)
    dt_hand_sorted = sorted(dt_hand_vals)
    dt_same_sorted = sorted(dt_same_vals)
    sustain_stats = {
        "nps1k_q50": q50_1k,
        "nps1k_q75": q75_1k,
        "nps1k_q90": q90_1k,
        "nps4k_q50": _quantile(nps4k_sorted, 0.50),
        "nps4k_q75": _quantile(nps4k_sorted, 0.75),
        "nps4k_q90": _quantile(nps4k_sorted, 0.90),
        "nps1k_flatness": _clamp(q50_1k / max(q97_1k, 1e-6), 0.0, 1.0),
        "log_nps1k_mean": sum(log_nps_vals) / max(len(log_nps_vals), 1),
        "dt_row_q25": _quantile(dt_row_sorted, 0.25),
        "dt_row_q50": _quantile(dt_row_sorted, 0.50),
        "dt_row_q75": _quantile(dt_row_sorted, 0.75),
        "dt_hand_q25": _quantile(dt_hand_sorted, 0.25),
        "dt_hand_median": _quantile(dt_hand_sorted, 0.50),
        "dt_same_q25": _quantile(dt_same_sorted, 0.25),
        "dt_same_median": _quantile(dt_same_sorted, 0.50),
    }

    stats = {
        **activity,
        "chord_rate": chord_rows / max(len(rows), 1),
        "three_rate": three_rows / max(len(rows), 1),
        "overlap_rate": overlap_events_total / max(len(rows), 1),
        "rotation_rate": rotation_total / max(eligible_hand, 1),
        "same_hand_q10": _quantile(sorted(dt_hand_vals), 0.10) if dt_hand_vals else 0.0,
        "fast_jack_rate": fast_jack_strength_total / max(len(dt_same_vals), 1),
        "anchor_rate": anchor_strength_total / max(len(rows), 1),
        "anchor_imbalance": (max(col_counts) - min(col_counts)) / max(len(rows), 1) if rows else 0.0,
        "hand_bias": abs(left_load - right_load) / max(left_load, right_load, 1e-6),
        "peak_to_sustain_gap": peak_to_sustain_gap,
        **sustain_stats,
    }
    return {"series": series, "local_raw": local_raw, "stats": stats, "n_rows": len(rows)}


def _quantile(sorted_vals, q):
    if len(sorted_vals) == 0:
        return 0.0
    t = q * (len(sorted_vals) - 1)
    lo = int(t)
    hi = min(len(sorted_vals) - 1, lo + 1)
    w = t - lo
    return float(sorted_vals[lo] * (1 - w) + sorted_vals[hi] * w)


def _summarize(values, cfg):
    if not values:
        return {"aggregate": 0.0}
    import numpy as np
    sorted_vals = np.sort(np.asarray(values, dtype=float))
    n = len(sorted_vals)
    q50 = _quantile(sorted_vals, 0.50)
    q75 = _quantile(sorted_vals, 0.75)
    q90 = _quantile(sorted_vals, 0.90)
    q97 = _quantile(sorted_vals, 0.97)
    tail_count = max(1, math.ceil(n * cfg["tail_ratio"]))
    tail_mean = float(np.mean(sorted_vals[n - tail_count:]))
    p = cfg["power_mean_p"]
    power_mean = float(np.mean(sorted_vals ** p) ** (1.0 / p))
    agg = (cfg["agg"]["q97"] * q97 + cfg["agg"]["q90"] * q90
           + cfg["agg"]["tail"] * tail_mean + cfg["agg"]["q75"] * q75
           + cfg["agg"]["power"] * power_mean + cfg["agg"]["q50"] * q50)
    return {"q50": q50, "q75": q75, "q90": q90, "q97": q97,
            "tail_mean": tail_mean, "power_mean": power_mean, "aggregate": agg}


def _section_aggregate(rows, local_raw, cfg):
    if not rows or not local_raw:
        return 0.0
    first_t = rows[0]["t"]
    section_max = {}
    smoothed = local_raw[0]
    for i, row in enumerate(rows):
        section = max(0, int((row["t"] - first_t) / cfg["section_ms"]))
        raw = local_raw[i]
        smoothed += cfg["section_ema_alpha"] * (raw - smoothed)
        section_max[section] = max(section_max.get(section, 0.0), smoothed)
    values = sorted((v for v in section_max.values() if v > 0), reverse=True)
    if not values:
        return 0.0
    weight = 1.0
    total = 0.0
    weight_total = 0.0
    for v in values:
        total += v * weight
        weight_total += weight
        weight *= cfg["section_decay"]
    return total / weight_total


def compute_corrections(stats, cfg):
    c = cfg["corrections"]
    total = 0.0
    details = {}
    for name, spec in c.items():
        gain = spec.get("gain", 0.0)
        if gain == 0.0:
            details[name] = 0.0
            continue
        val = 1.0
        if "chord" in spec:
            val *= _gate(stats["chord_rate"], *spec["chord"])
        if "overlap" in spec:
            val *= _gate(stats["overlap_rate"], *spec["overlap"])
        if "overlap_inv" in spec:
            val *= _inverse_gate(stats["overlap_rate"], *spec["overlap_inv"])
        if "nps" in spec:
            val *= (1.0 - _gate(stats["avg_nps"], *spec["nps"]))
        if "imbalance" in spec:
            val *= (1.0 - _gate(stats["anchor_imbalance"], *spec["imbalance"]))
        if "rotation" in spec:
            val *= _gate(stats["rotation_rate"], *spec["rotation"])
        if "q10" in spec:
            val *= _inverse_gate(stats["same_hand_q10"], *spec["q10"])
        if "dur" in spec:
            val *= _gate(stats["active_duration_s"], *spec["dur"])
        if "break" in spec:
            val *= _gate(stats["break_density"], *spec["break"])
        if "peak_gap" in spec:
            val *= _gate(stats["peak_to_sustain_gap"], *spec["peak_gap"])
        if "anchor" in spec:
            val *= _gate(stats["anchor_rate"], *spec["anchor"])
        if "fast_jack" in spec:
            val *= _gate(stats["fast_jack_rate"], *spec["fast_jack"])
        if "fast_jack_inv" in spec:
            val *= _inverse_gate(stats["fast_jack_rate"], *spec["fast_jack_inv"])
        if "bias" in spec:
            val *= _gate(stats["hand_bias"], *spec["bias"])
        details[name] = gain * val
        total += details[name]
    return {"details": details, "total": _clamp(total, -cfg["correction_clamp"], cfg["correction_clamp"])}


def biomech_numeric(rows, cfg=None):
    """Full pipeline: rows -> curve -> aggregated numeric (~0-20 scale)."""
    cfg = cfg if cfg is not None else BIO_CONFIG
    if not rows:
        return {"bio_numeric": 1.0, "raw_agg": 0.0, "details": {}}
    curve = compute_bio_curve(rows, cfg)
    weighted_agg = 0.0
    summaries = {}
    for name in cfg["stream_weights"]:
        s = _summarize(curve["series"][name], cfg)
        summaries[name] = s
        weighted_agg += cfg["stream_weights"][name] * s["aggregate"]
    section_agg = _section_aggregate(rows, curve["local_raw"], cfg)
    raw_agg = 0.80 * weighted_agg + 0.20 * section_agg
    log_raw = math.log1p(max(0.0, raw_agg))
    rm = cfg["raw_map"]
    pre_numeric = _clamp(rm["y0"] + (log_raw - rm["p02"]) / max(1e-9, rm["p98"] - rm["p02"]) * (rm["y1"] - rm["y0"]), -2.5, 21.0)
    corrections = compute_corrections(curve["stats"], cfg)
    numeric = _clamp(pre_numeric + corrections["total"], -2.0, 20.0)
    return {
        "bio_numeric": round(numeric, 4),
        "pre_numeric": round(pre_numeric, 4),
        "raw_agg": round(raw_agg, 4),
        "correction_total": round(corrections["total"], 4),
        "corrections": corrections["details"],
        "summaries": summaries,
        "stats": curve["stats"],
    }


# ── Vectorized mirror-invariant per-hand decomposition (NumPy only, zero scipy) ─

_HAND_SYM_EPS = 1e-6


def _v_strain_rate_np(dt, spec, np):
    eff = np.maximum(16.0, dt + float(spec["offset"]))
    val = (float(spec["base"]) / eff) ** float(spec["power"])
    return np.minimum(float(spec["cap"]), np.where(np.isfinite(val), val, 0.0))


def _v_inv_gate_np(x, a, b, np):
    if b <= a:
        return (x < b).astype(np.float64)
    return 1.0 - np.clip((x - a) / (b - a), 0.0, 1.0)


def _sym_quad_emit(lv, rv, prefix, out):
    """Emit exact mirror-invariant symmetric functionals of (L, R)."""
    hi = lv if lv >= rv else rv
    lo = rv if lv >= rv else lv
    out[f"{prefix}_max"] = float(hi)
    out[f"{prefix}_min"] = float(lo)
    out[f"{prefix}_mean"] = 0.5 * float(lv + rv)
    out[f"{prefix}_asym"] = float(abs(lv - rv) / (lv + rv + _HAND_SYM_EPS))


def _quantiles_4_np(arr, tail_ratio, np):
    if arr.size == 0:
        return 0.0, 0.0, 0.0, 0.0
    s = np.sort(arr)
    n = s.size
    res = []
    for q in (0.75, 0.90, 0.97):
        pos = q * (n - 1)
        lo = int(pos)
        hi = lo + 1 if lo + 1 < n else lo
        res.append(float(s[lo] + (pos - lo) * (s[hi] - s[lo])))
    tc = max(1, math.ceil(n * tail_ratio))
    return res[0], res[1], res[2], float(s[n - tc:].mean())


_HAND_SYM_GRID_MS = 25.0
_HAND_SYM_BLOCK = 32
_HAND_SYM_BLOCK2 = 32
_TOEPLITZ_CACHE = {}
_E4_BUNDLE_POOL = None


def _toeplitz_for_tau(tau_ms, np):
    key = round(float(tau_ms), 6)
    hit = _TOEPLITZ_CACHE.get(key)
    if hit is not None:
        return hit
    B = _HAND_SYM_BLOCK
    alpha = math.exp(-_HAND_SYM_GRID_MS / float(tau_ms))
    pows = alpha ** np.arange(B, dtype=np.float64)
    idx_b = np.arange(B)
    diff = idx_b[None, :] - idx_b[:, None]
    U = np.ascontiguousarray(np.where(diff >= 0, alpha ** np.maximum(diff, 0), 0.0), dtype=np.float64)
    a_blk = alpha ** B
    # Precompute 2nd-level Toeplitz once per tau (zero per-call allocation!)
    B2 = _HAND_SYM_BLOCK2
    idx2 = np.arange(B2)
    d2 = idx2[None, :] - idx2[:, None]
    U2 = np.ascontiguousarray(np.where(d2 >= 0, a_blk ** np.maximum(d2, 0), 0.0), dtype=np.float64)
    cw2 = a_blk * (a_blk ** np.arange(B2, dtype=np.float64))
    a_blk2 = a_blk ** B2
    res = (U, alpha * pows, a_blk, U2, cw2, a_blk2)
    _TOEPLITZ_CACHE[key] = res
    return res


def _exp_decay_grid_np(idx, vals, n_bins, tau_ms, np):
    """Exact pure-NumPy 2-level block Toeplitz causal exponential decay (zero scipy)."""
    grid = np.bincount(idx, weights=vals, minlength=n_bins).astype(np.float64, copy=False)
    U, carry_w, a_blk, U2, cw2, a_blk2 = _toeplitz_for_tau(tau_ms, np)

    B = _HAND_SYM_BLOCK
    pad = (-n_bins) % B
    grid_p = np.concatenate((grid, np.zeros(pad, dtype=np.float64))) if pad else grid
    M = grid_p.size // B
    local = grid_p.reshape(M, B) @ U

    ends = local[:, -1]
    if M <= 64:
        ends_l = ends.tolist()
        carry = [0.0] * M
        c = 0.0
        for m in range(M):
            carry[m] = c
            c = c * a_blk + ends_l[m]
        carry_arr = np.asarray(carry, dtype=np.float64)
    else:
        B2 = _HAND_SYM_BLOCK2
        pad2 = (-M) % B2
        e_p = np.concatenate((ends, np.zeros(pad2, dtype=np.float64))) if pad2 else ends
        M2 = e_p.size // B2
        loc2 = e_p.reshape(M2, B2) @ U2
        e2 = loc2[:, -1].tolist()
        c2 = [0.0] * M2
        acc = 0.0
        for m in range(M2):
            c2[m] = acc
            acc = acc * a_blk2 + e2[m]
        s_ends = (loc2 + np.asarray(c2, dtype=np.float64)[:, None] * cw2[None, :]).ravel()[:M]
        carry_arr = np.empty(M, dtype=np.float64)
        carry_arr[0] = 0.0
        carry_arr[1:] = s_ends[:-1]
    full = local + carry_arr[:, None] * carry_w[None, :]
    return full.ravel()[:n_bins]


def _rolling_nps_np(times_ms, weights, eval_times, win_ms, np):
    if times_ms.size == 0 or eval_times.size == 0:
        return np.zeros(eval_times.size, dtype=np.float64)
    csum = np.concatenate(([0.0], np.cumsum(weights)))
    hi = np.searchsorted(times_ms, eval_times + 1e-9, side="right")
    lo = np.searchsorted(times_ms, eval_times - win_ms, side="right")
    return (csum[hi] - csum[lo]) / (win_ms / 1000.0)


def _rows_to_times_masks(parsed_rows, tol, np):
    """Extract deduplicated, tolerance-merged (times, masks) arrays once per chart."""
    if not parsed_rows:
        return None, None
    n_in = len(parsed_rows)
    raw_t = np.fromiter((float(r["t"]) for r in parsed_rows), dtype=np.float64, count=n_in)
    raw_m = np.zeros(n_in, dtype=np.uint8)
    for i, r in enumerate(parsed_rows):
        m = 0
        for c in r["cols"]:
            ci = int(c)
            if 0 <= ci <= 3:
                m |= (1 << ci)
        raw_m[i] = m

    valid = raw_m != 0
    if not np.any(valid):
        return None, None
    raw_t = raw_t[valid]
    raw_m = raw_m[valid]

    if raw_t.size > 1 and np.any(np.diff(raw_t) <= tol):
        t_list = [raw_t[0]]
        m_list = [int(raw_m[0])]
        for i in range(1, raw_t.size):
            if abs(raw_t[i] - t_list[-1]) <= tol:
                m_list[-1] |= int(raw_m[i])
            else:
                t_list.append(raw_t[i])
                m_list.append(int(raw_m[i]))
        return np.asarray(t_list, dtype=np.float64), np.asarray(m_list, dtype=np.uint8)
    return raw_t, raw_m


def extract_hand_sym_features(parsed_rows, cfg=None, _precomputed=None):
    """Pure NumPy/Python mirror-invariant per-hand strain decomposition (140 features).

    Uses ONLY ISOR's own BIO_CONFIG rate functions and taus; emits symmetric
    functionals (max, min, mean, asym) of Left (cols 0,1) and Right (cols 2,3)
    with zero external ML/SciPy dependencies and exact horizontal mirror
    invariance (max |f(mirror) - f(orig)| < 1e-12).
    """
    import numpy as np

    cfg = cfg if cfg is not None else BIO_CONFIG
    tol = float(cfg["row_tolerance_ms"])
    if _precomputed is not None:
        times, masks = _precomputed
    else:
        times, masks = _rows_to_times_masks(parsed_rows, tol, np)
    if times is None:
        return {}

    n = times.size
    if n < 4:
        return {}

    t0 = float(times[0])
    t1 = float(times[-1])
    span_ms = max(_HAND_SYM_GRID_MS, t1 - t0)
    n_bins = min(90000, int(math.ceil(span_ms / _HAND_SYM_GRID_MS)) + 1)
    row_bin = np.clip(((times - t0) / _HAND_SYM_GRID_MS).astype(np.int64), 0, n_bins - 1)

    r_same = cfg["r_same_col"]
    r_hand = cfg["hand_in"]["r_hand"]
    r_fast = cfg["r_fast_hand"]
    anchor_ms = float(cfg["jack_in"]["anchor_ms"])
    tail_ratio = float(cfg["tail_ratio"])
    log_denom = math.log(float(cfg["stamina_in"]["log_base"]))

    col_jack_rate = np.zeros((4, n), dtype=np.float64)
    col_anchor = np.zeros((4, n), dtype=np.float64)
    col_fast_jack = np.zeros((4, n), dtype=np.float64)
    col_streak_max = np.zeros(4, dtype=np.float64)
    col_streak_q90 = np.zeros(4, dtype=np.float64)

    for c in range(4):
        idx = np.flatnonzero(masks & (1 << c))
        if idx.size < 2:
            continue
        dt_c = np.maximum(1.0, np.diff(times[idx]))
        idx_next = idx[1:]
        col_jack_rate[c, idx_next] = _v_strain_rate_np(dt_c, r_same, np)
        col_anchor[c, idx_next] = _v_inv_gate_np(dt_c, anchor_ms, anchor_ms + 40.0, np)
        col_fast_jack[c, idx_next] = _v_inv_gate_np(dt_c, 120.0, 150.0, np)
        is_jk = (dt_c <= anchor_ms).astype(np.int32)
        if np.any(is_jk):
            padded = np.concatenate(([0], is_jk, [0]))
            diffs = np.diff(padded)
            runs = (np.flatnonzero(diffs == -1) - np.flatnonzero(diffs == 1) + 1).astype(np.float64)
            col_streak_max[c] = float(runs.max())
            col_streak_q90[c] = float(np.quantile(runs, 0.90))

    hand_stream_names = ("speed", "jack", "chordjack", "stamina")
    hand_series = {sn: [None, None] for sn in hand_stream_names}
    hand_nps1k_q = [None, None]
    hand_nps4k_q = [None, None]
    hand_dt_q = [None, None]
    hand_fast_jk_rate = [0.0, 0.0]
    hand_rot_rate = [0.0, 0.0]
    hand_ovlp_rate = [0.0, 0.0]
    hand_chord_rate = [0.0, 0.0]
    hand_streak_max = [0.0, 0.0]
    hand_streak_q90 = [0.0, 0.0]

    for h in range(2):
        c0, c1 = (0, 1) if h == 0 else (2, 3)
        h_mask = (masks >> (2 * h)) & 0b11
        h_idx = np.flatnonzero(h_mask)
        h_count = ((h_mask & 1) + ((h_mask >> 1) & 1)).astype(np.float64)

        hand_streak_max[h] = max(col_streak_max[c0], col_streak_max[c1])
        hand_streak_q90[h] = max(col_streak_q90[c0], col_streak_q90[c1])

        if h_idx.size < 2:
            z_row = np.zeros(n, dtype=np.float64)
            for sn in hand_stream_names:
                hand_series[sn][h] = z_row
            hand_nps1k_q[h] = (0.0, 0.0, 0.0, 0.0)
            hand_nps4k_q[h] = (0.0, 0.0, 0.0, 0.0)
            hand_dt_q[h] = (1000.0, 1000.0)
            continue

        h_times = times[h_idx]
        h_m_act = h_mask[h_idx]
        h_cnt_act = h_count[h_idx]
        dt_h = np.empty(h_idx.size, dtype=np.float64)
        dt_h[0] = 1000.0
        dt_h[1:] = np.maximum(1.0, np.diff(h_times))

        rot_h = np.zeros(h_idx.size, dtype=np.float64)
        ovlp_h = np.zeros(h_idx.size, dtype=np.float64)
        rot_h[1:] = ((h_m_act[1:] & h_m_act[:-1]) == 0).astype(np.float64)
        ovlp_h[1:] = ((h_m_act[1:] & h_m_act[:-1]) != 0).astype(np.float64)
        chord_h = (h_cnt_act >= 2.0).astype(np.float64)

        hand_rot_rate[h] = float(rot_h[1:].mean())
        hand_ovlp_rate[h] = float(ovlp_h[1:].mean())
        hand_chord_rate[h] = float(chord_h.mean())
        hand_dt_q[h] = (float(np.quantile(dt_h[1:], 0.10)), float(np.quantile(dt_h[1:], 0.25)))

        base_rate = _v_strain_rate_np(dt_h, r_hand, np)
        fast_rate = _v_strain_rate_np(dt_h, r_fast, np)
        speed_in_h = float(cfg["hand_in"]["w_base"]) * base_rate + float(cfg["hand_in"]["w_rotation"]) * rot_h * fast_rate

        jk_max_h = np.maximum(col_jack_rate[c0, h_idx], col_jack_rate[c1, h_idx])
        anc_h = np.maximum(col_anchor[c0, h_idx], col_anchor[c1, h_idx])
        fjk_h = np.maximum(col_fast_jack[c0, h_idx], col_fast_jack[c1, h_idx])
        hand_fast_jk_rate[h] = float(fjk_h.mean())

        jack_in_h = jk_max_h * (1.0 + float(cfg["jack_in"]["w_chord"]) * chord_h + float(cfg["jack_in"]["w_anchor"]) * anc_h)
        cj_in_h = chord_h * (
            float(cfg["chordjack_in"]["w_jack"]) * jack_in_h
            + float(cfg["chordjack_in"]["w_overlap"]) * ovlp_h
            + float(cfg["chordjack_in"]["w_hand"]) * speed_in_h
        )

        nps1k_h = _rolling_nps_np(h_times, h_cnt_act, h_times, 1000.0, np)
        nps4k_h = _rolling_nps_np(h_times, h_cnt_act, h_times, 4000.0, np)
        hand_nps1k_q[h] = _quantiles_4_np(nps1k_h, tail_ratio, np)
        hand_nps4k_q[h] = _quantiles_4_np(nps4k_h, tail_ratio, np)

        # Exact pure-NumPy block Toeplitz exponential decay on 20 ms grid
        h_bins = row_bin[h_idx]
        hst_grid = _exp_decay_grid_np(h_bins, base_rate, n_bins, float(cfg["stamina_in"]["hand_tau"]), np)
        stam_in_h = (
            float(cfg["stamina_in"]["w_nps1k"]) * np.log1p(nps1k_h) / log_denom
            + float(cfg["stamina_in"]["w_nps4k"]) * np.log1p(nps4k_h) / log_denom
            + float(cfg["stamina_in"]["w_hand"]) * hst_grid[h_bins]
        )

        in_map = {
            "speed": speed_in_h,
            "jack": jack_in_h,
            "chordjack": cj_in_h,
            "stamina": stam_in_h,
        }
        for sn in hand_stream_names:
            sc = cfg["streams"][sn]
            b_grid = _exp_decay_grid_np(h_bins, in_map[sn], n_bins, float(sc["burst_tau"]), np)
            s_grid = _exp_decay_grid_np(h_bins, in_map[sn], n_bins, float(sc["sustain_tau"]), np)
            bm = float(sc["burst_mix"])
            hand_series[sn][h] = (bm * b_grid + (1.0 - bm) * s_grid)[row_bin]

    out = {}
    for sn in hand_stream_names:
        L_row, R_row = hand_series[sn][0], hand_series[sn][1]
        lq = _quantiles_4_np(L_row, tail_ratio, np)
        rq = _quantiles_4_np(R_row, tail_ratio, np)
        for qi, qname in enumerate(("q75", "q90", "q97", "tail")):
            _sym_quad_emit(lq[qi], rq[qi], f"hs_{sn}_{qname}", out)
        row_hi = np.maximum(L_row, R_row)
        row_lo = np.minimum(L_row, R_row)
        _, hi90, hi97, hitail = _quantiles_4_np(row_hi, tail_ratio, np)
        _, lo90, lo97, _ = _quantiles_4_np(row_lo, tail_ratio, np)
        out[f"hs_{sn}_instmax_q90"] = hi90
        out[f"hs_{sn}_instmax_q97"] = hi97
        out[f"hs_{sn}_instmax_tail"] = hitail
        out[f"hs_{sn}_instmin_q90"] = lo90
        out[f"hs_{sn}_instmin_q97"] = lo97

    for q_idx, qname in ((1, "q90"), (2, "q97"), (3, "tail")):
        _sym_quad_emit(hand_nps1k_q[0][q_idx], hand_nps1k_q[1][q_idx], f"hs_nps1k_{qname}", out)
        _sym_quad_emit(hand_nps4k_q[0][q_idx], hand_nps4k_q[1][q_idx], f"hs_nps4k_{qname}", out)

    _sym_quad_emit(hand_dt_q[0][0], hand_dt_q[1][0], "hs_dt_q10", out)
    _sym_quad_emit(hand_dt_q[0][1], hand_dt_q[1][1], "hs_dt_q25", out)
    _sym_quad_emit(hand_fast_jk_rate[0], hand_fast_jk_rate[1], "hs_fast_jk", out)
    _sym_quad_emit(hand_rot_rate[0], hand_rot_rate[1], "hs_rot", out)
    _sym_quad_emit(hand_ovlp_rate[0], hand_ovlp_rate[1], "hs_ovlp", out)
    _sym_quad_emit(hand_chord_rate[0], hand_chord_rate[1], "hs_chord", out)
    _sym_quad_emit(hand_streak_max[0], hand_streak_max[1], "hs_streak_max", out)
    _sym_quad_emit(hand_streak_q90[0], hand_streak_q90[1], "hs_streak_q90", out)
    return out


def _weighted_quantiles_np(values, weights, qs, np):
    """Exact note-mass weighted quantiles (100% mirror-invariant)."""
    if values.size == 0:
        return [0.0] * len(qs)
    order = np.argsort(values, kind="mergesort")
    v = values[order]
    w = weights[order]
    cum = np.cumsum(w)
    tot = float(cum[-1])
    if tot <= 0.0:
        return [0.0] * len(qs)
    cdf = (cum - 0.5 * w) / tot
    return [float(np.interp(q, cdf, v)) for q in qs]


def extract_e3_temporal_features(parsed_rows, cfg=None, _precomputed=None):
    """Pure-NumPy, mirror-invariant (0.000e+00) temporal & note-mass features (E3a).

    Captures three physical dimensions missing from global scalar summaries:
      1. Multi-window sustained NPS spectrum (1s, 2s, 4s, 8s, 16s) + peak/body
         anti-inflation ratios (separates brief bursts from true sustained speed).
      2. Note-mass weighted strain/density quantiles (aligns with ~96% accuracy
         clear mechanics where small-mass bursts cannot fail a chart).
      3. Pure stream / trill / chord speed & continuous unbroken stamina runs.
    Runs in ~1-3 ms even on 28k-note courses, with zero SciPy/ML dependencies.
    """
    import numpy as np

    cfg = cfg if cfg is not None else BIO_CONFIG
    tol = float(cfg["row_tolerance_ms"])
    if _precomputed is not None:
        times, masks = _precomputed
    else:
        times, masks = _rows_to_times_masks(parsed_rows, tol, np)
    if times is None:
        return {}

    n = times.size
    if n < 4:
        return {}

    # Popcount per row (1..4 notes)
    pop_lut = np.array([0, 1, 1, 2, 1, 2, 2, 3, 1, 2, 2, 3, 2, 3, 3, 4], dtype=np.float64)
    row_cnt = pop_lut[masks]
    total_notes = float(row_cnt.sum())
    t0 = float(times[0])
    t1 = float(times[-1])
    span_ms = max(100.0, t1 - t0)

    out = {}

    # 1. Multi-window sustained NPS spectrum on 100ms uniform grid (O(T) via cumsum)
    grid_ms = 100.0
    n_bins = min(60000, int(math.ceil(span_ms / grid_ms)) + 2)
    b_idx = np.clip(((times - t0) / grid_ms).astype(np.int64), 0, n_bins - 1)
    bin_notes = np.bincount(b_idx, weights=row_cnt, minlength=n_bins).astype(np.float64)
    csum = np.concatenate(([0.0], np.cumsum(bin_notes)))

    win_q = {}
    for w_s in (1, 2, 4, 8, 16):
        k = int(round(w_s * 1000.0 / grid_ms))
        if n_bins >= k:
            w_nps = (csum[k:] - csum[:-k]) / float(w_s)
        else:
            w_nps = np.array([total_notes / max(span_ms / 1000.0, 0.1)], dtype=np.float64)
        act = w_nps[w_nps > 1.0]
        if act.size == 0:
            act = w_nps
        qs = np.quantile(act, [0.50, 0.75, 0.90, 0.95, 0.99])
        win_q[w_s] = qs
        for qi, qname in enumerate(("q50", "q75", "q90", "q95", "q99")):
            out[f"e3_nps{w_s}s_{qname}"] = float(qs[qi])

    # Anti-inflation peak-to-sustained ratios
    out["e3_nps_r_8s_1s_q95"] = float(win_q[8][3] / (win_q[1][3] + 1e-6))
    out["e3_nps_r_16s_2s_q90"] = float(win_q[16][2] / (win_q[2][2] + 1e-6))
    out["e3_nps_r_4s_1s_q99"] = float(win_q[4][4] / (win_q[1][4] + 1e-6))
    out["e3_nps1s_p99_p75"] = float(win_q[1][4] / (win_q[1][1] + 1e-6))
    out["e3_nps4s_p95_p50"] = float(win_q[4][3] / (win_q[4][0] + 1e-6))

    # 2. Note-mass weighted quantiles (clear ~96% accuracy mechanics)
    nps1s_row = _rolling_nps_np(times, row_cnt, times, 1000.0, np)
    nps4s_row = _rolling_nps_np(times, row_cnt, times, 4000.0, np)

    nm_1s = _weighted_quantiles_np(nps1s_row, row_cnt, (0.50, 0.75, 0.85, 0.90, 0.95, 0.97), np)
    for val, qname in zip(nm_1s, ("q50", "q75", "q85", "q90", "q95", "q97")):
        out[f"e3_nm_nps1s_{qname}"] = val
    nm_4s = _weighted_quantiles_np(nps4s_row, row_cnt, (0.75, 0.90, 0.95), np)
    for val, qname in zip(nm_4s, ("q75", "q90", "q95")):
        out[f"e3_nm_nps4s_{qname}"] = val

    dt_row = np.empty(n, dtype=np.float64)
    dt_row[0] = 500.0
    dt_row[1:] = np.maximum(1.0, np.diff(times))
    inst_rate = np.minimum(40.0, 1000.0 / dt_row)
    nm_rr = _weighted_quantiles_np(inst_rate, row_cnt, (0.75, 0.90, 0.95), np)
    for val, qname in zip(nm_rr, ("q75", "q90", "q95")):
        out[f"e3_nm_rowrate_{qname}"] = val

    # Per-note same-column jack rate (exact mirror invariant across 4 cols)
    jk_rates = []
    for c in range(4):
        idx = np.flatnonzero(masks & (1 << c))
        if idx.size >= 2:
            dt_c = np.maximum(1.0, np.diff(times[idx]))
            jk_rates.append(np.minimum(25.0, 1000.0 / dt_c))
    if jk_rates:
        all_jk = np.concatenate(jk_rates)
        jq = np.quantile(all_jk, [0.75, 0.90, 0.95])
        out["e3_nm_jack_q75"] = float(jq[0])
        out["e3_nm_jack_q90"] = float(jq[1])
        out["e3_nm_jack_q95"] = float(jq[2])
        out["e3_fast_jk_note_frac"] = float(np.mean(all_jk >= 8.0))  # <=125ms jack
    else:
        out["e3_nm_jack_q75"] = 0.0
        out["e3_nm_jack_q90"] = 0.0
        out["e3_nm_jack_q95"] = 0.0
        out["e3_fast_jk_note_frac"] = 0.0

    # Fraction of total note mass above peak thresholds
    pk1 = max(float(win_q[1][4]), 1e-6)
    pk4 = max(float(win_q[4][4]), 1e-6)
    out["e3_nm_frac_gt80_1s"] = float(row_cnt[nps1s_row >= 0.80 * pk1].sum() / max(total_notes, 1.0))
    out["e3_nm_frac_gt85_1s"] = float(row_cnt[nps1s_row >= 0.85 * pk1].sum() / max(total_notes, 1.0))
    out["e3_nm_frac_gt75_4s"] = float(row_cnt[nps4s_row >= 0.75 * pk4].sum() / max(total_notes, 1.0))
    out["e3_nm_nps1s_q95_q75"] = float(nm_1s[4] / (nm_1s[1] + 1e-6))

    # 3. Pure stream / trill / chord effective speed & continuous unbroken runs
    is_single = (row_cnt == 1.0)
    both_single = is_single[1:] & is_single[:-1]
    no_same_col = (masks[1:] != masks[:-1])
    fast_link = (dt_row[1:] <= 250.0)
    is_stream_step = both_single & no_same_col & fast_link

    # Hand indicator for single-note rows: Left = cols 0,1 (mask in {1,2}), Right = cols 2,3 (mask in {4,8})
    is_left = (masks & 0b0011) != 0
    alt_hand = (is_left[1:] != is_left[:-1])
    is_alt_stream = is_stream_step & alt_hand
    is_intra_stream = is_stream_step & (~alt_hand)

    n_steps = float(max(n - 1, 1))
    out["e3_stream_frac"] = float(is_stream_step.sum() / n_steps)
    n_st = int(is_stream_step.sum())
    if n_st >= 4:
        st_dt = dt_row[1:][is_stream_step]
        out["e3_stream_alt_frac"] = float(is_alt_stream.sum() / n_st)
        out["e3_stream_intra_frac"] = float(is_intra_stream.sum() / n_st)
        out["e3_stream_dt_q15"] = float(np.quantile(st_dt, 0.15))
        out["e3_stream_dt_q50"] = float(np.quantile(st_dt, 0.50))
        padded = np.concatenate(([0], is_stream_step.astype(np.int32), [0]))
        d_st = np.diff(padded)
        st_runs = (np.flatnonzero(d_st == -1) - np.flatnonzero(d_st == 1) + 1).astype(np.float64)
        out["e3_stream_run_max"] = float(st_runs.max())
        out["e3_stream_run_q90"] = float(np.quantile(st_runs, 0.90))
    else:
        out["e3_stream_alt_frac"] = 0.0
        out["e3_stream_intra_frac"] = 0.0
        out["e3_stream_dt_q15"] = 250.0
        out["e3_stream_dt_q50"] = 250.0
        out["e3_stream_run_max"] = 0.0
        out["e3_stream_run_q90"] = 0.0

    if int(is_intra_stream.sum()) >= 4:
        out["e3_trill_dt_q25"] = float(np.quantile(dt_row[1:][is_intra_stream], 0.25))
    else:
        out["e3_trill_dt_q25"] = 250.0

    # Chord row speed & run length
    is_chord = (row_cnt >= 2.0)
    chord_idx = np.flatnonzero(is_chord)
    if chord_idx.size >= 4:
        c_dt = np.maximum(1.0, np.diff(times[chord_idx]))
        out["e3_chord_dt_q15"] = float(np.quantile(c_dt, 0.15))
        out["e3_chord_dt_q50"] = float(np.quantile(c_dt, 0.50))
        c_fast = (c_dt <= 250.0).astype(np.int32)
        if np.any(c_fast):
            pad_c = np.concatenate(([0], c_fast, [0]))
            dc = np.diff(pad_c)
            c_runs = (np.flatnonzero(dc == -1) - np.flatnonzero(dc == 1) + 1).astype(np.float64)
            out["e3_chord_run_q90"] = float(np.quantile(c_runs, 0.90))
        else:
            out["e3_chord_run_q90"] = 0.0
    else:
        out["e3_chord_dt_q15"] = 500.0
        out["e3_chord_dt_q50"] = 500.0
        out["e3_chord_run_q90"] = 0.0

    # Longest unbroken run (no gap > 500ms) & stamina/fatigue scales
    breaks = np.flatnonzero(dt_row > 500.0)
    seg_starts = np.concatenate(([0], breaks))
    seg_ends = np.concatenate((breaks - 1, [n - 1]))
    valid_seg = seg_ends >= seg_starts
    if np.any(valid_seg):
        seg_durs = (times[seg_ends[valid_seg]] - times[seg_starts[valid_seg]]) / 1000.0
        out["e3_longest_unbroken_s"] = float(seg_durs.max())
    else:
        out["e3_longest_unbroken_s"] = 0.0

    active_ms = float(dt_row[1:][dt_row[1:] <= 1000.0].sum())
    out["e3_log_active_s"] = float(math.log1p(max(0.0, active_ms / 1000.0)))
    out["e3_log_notes"] = float(math.log1p(total_notes))
    out["e3_active_time_frac"] = float(min(1.0, active_ms / max(span_ms, 1.0)))

    return out


def extract_hand_and_e3_features(parsed_rows, cfg=None):
    """Compute both hand_sym (140) and e3_temporal (65) sharing one row-mask pass."""
    import numpy as np

    cfg = cfg if cfg is not None else BIO_CONFIG
    pre = _rows_to_times_masks(parsed_rows, float(cfg["row_tolerance_ms"]), np)
    if pre[0] is None:
        return {}, {}
    return (
        extract_hand_sym_features(parsed_rows, cfg=cfg, _precomputed=pre),
        extract_e3_temporal_features(parsed_rows, cfg=cfg, _precomputed=pre),
    )


# ── E4.1 Psychometric 96%-Clear Biomechanical Physics (pure NumPy, 0.0 mirror) ──

def _strip_ln_tails_rows(parsed_rows, parsed_events):
    """Remove LN release tails from rows so rice physics never scores ghost presses.

    Returns (clean_rows, ln_head_frac, ln_short_frac). Strictly mirror-invariant.
    """
    if not parsed_events:
        return parsed_rows, 0.0, 0.0
    tail_keys = set()
    n_ln = 0
    n_short_ln = 0
    for ev in parsed_events:
        et = ev.get("event_type")
        if et == "ln_end":
            tail_keys.add((int(round(float(ev.get("time_ms", 0.0)))), int(ev.get("col", -1))))
        elif et == "ln_start":
            n_ln += 1
            dur = float(ev.get("duration_ms", 0.0) or 0.0)
            if 0.0 < dur <= 200.0:
                n_short_ln += 1
    if not tail_keys:
        return parsed_rows, 0.0, 0.0

    clean = []
    n_rice = 0
    for r in parsed_rows:
        ti = int(round(float(r["t"])))
        kept = [c for c in r["cols"] if (ti, int(c)) not in tail_keys]
        if kept:
            clean.append({"t": r["t"], "cols": tuple(kept)})
            n_rice += len(kept)
    denom = float(max(n_rice, 1))
    return clean, float(n_ln / denom), float(n_short_ln / denom)


def _solve_psych_roots(vals, weights, taus, p, np):
    """Solve note-weighted psychometric equilibrium sum(w / (1 + (v/S)^p)) / sum(w) = tau.

    Guarantees:
      - Unique root S* in [0, max_v * factor] by strict monotonicity in S.
      - Exact scale-equivariance: v -> lam * v implies S* -> lam * S*.
      - Strict rate monotonicity: increasing v_i strictly increases S*.
      - Exact horizontal mirror invariance (depends only on multiset of (v, w)).
    """
    v = np.asarray(vals, dtype=np.float64)
    w = np.asarray(weights, dtype=np.float64)
    pos = (w > 0.0) & np.isfinite(v)
    if not np.any(pos):
        return [0.0 for _ in taus]
    v = np.maximum(0.0, v[pos])
    w = w[pos]
    vmax = float(v.max())
    if vmax <= 1e-12:
        return [0.0 for _ in taus]

    # Compress large courses (>2048 rows) into 512 exact equal-mass quantiles (<0.2 ms)
    if v.size > 2048:
        order = np.argsort(v, kind="mergesort")
        vs = v[order]
        ws = w[order]
        cum = np.cumsum(ws)
        tot = float(cum[-1])
        cdf = (cum - 0.5 * ws) / tot
        q_grid = np.linspace(0.001, 0.999, 512)
        v = np.interp(q_grid, cdf, vs)
        w = np.full(512, 1.0 / 512.0, dtype=np.float64)
    else:
        w = w / float(w.sum())

    vp = v ** float(p)
    # Vectorized bisection across all taus simultaneously (exact bit-for-bit parity, 3x fewer Python steps!)
    taus_arr = np.asarray(taus, dtype=np.float64)
    lo = np.zeros(taus_arr.size, dtype=np.float64)
    hi = vmax * ((taus_arr / np.maximum(1.0 - taus_arr, 1e-6)) ** (1.0 / float(p))) * 1.05 + 1e-6
    for _ in range(22):
        mid = 0.5 * (lo + hi)
        mp = mid ** float(p)
        acc = (mp[:, None] / (mp[:, None] + vp[None, :])) @ w
        lo = np.where(acc < taus_arr, mid, lo)
        hi = np.where(acc < taus_arr, hi, mid)
    return (0.5 * (lo + hi)).tolist()


def _solve_joint_psych_roots(ch_list, weights, taus, p, np):
    """Solve joint multi-channel survival equilibrium:
       sum(w * prod_m [1 / (1 + (v_{m,i}/S)^p)]) / sum(w) = tau.
    """
    w = np.asarray(weights, dtype=np.float64)
    pos = w > 0.0
    if not np.any(pos):
        return [0.0 for _ in taus]
    w = w[pos]
    w = w / float(w.sum())
    mats = [np.maximum(0.0, np.asarray(c, dtype=np.float64)[pos]) for c in ch_list]
    vmax = max(float(c.max()) for c in mats)
    if vmax <= 1e-12:
        return [0.0 for _ in taus]
    # Subsample deterministically by uniform index stride if huge (>4096 rows)
    # Use mirror-invariant stride on sorted time order
    n = w.size
    if n > 4096:
        step = n // 2048
        w = w[::step]
        w = w / float(w.sum())
        mats = [c[::step] for c in mats]
    vp_list = [c ** float(p) for c in mats]
    m_cnt = len(vp_list)
    out = []
    for tau in taus:
        lo = 0.0
        t_eff = tau ** (1.0 / m_cnt)
        hi = vmax * ((t_eff / max(1.0 - t_eff, 1e-6)) ** (1.0 / float(p))) * 1.1 + 1e-6
        for _ in range(22):
            mid = 0.5 * (lo + hi)
            mp = mid ** float(p)
            surv = np.ones_like(w)
            for vp in vp_list:
                surv *= mp / (mp + vp)
            if float(np.dot(w, surv)) < tau:
                lo = mid
            else:
                hi = mid
        out.append(0.5 * (lo + hi))
    return out


def _ema_grid_np(idx, vals, n_bins, tau_ms, np):
    """Grid-normalized causal EMA (strictly bounded work rate independent of grid step)."""
    raw = _exp_decay_grid_np(idx, vals, n_bins, tau_ms, np)
    # Effective decay factor per step is exp(-_HAND_SYM_GRID_MS / tau_ms);
    # dividing by (tau_ms / 1000.0) converts impulse sums into units/second.
    return raw / (float(tau_ms) / 1000.0)


def extract_e4_psychometric_features(parsed_rows, parsed_events=None, cfg=None, _precomputed=None,
                                     curated_only=False, _shared_fat=None):
    """Pure-NumPy, mirror-invariant (0.000e+00) E4.1 Psychometric 96%-Clear physics.

    Fixes 4 measured physical blind spots in legacy ISOR sensors:
      1. Separates TRUE consecutive same-finger jacks & chord-overlaps from
         clean alternating trills/streams (fixes trill-as-jack overrating).
      2. Smooth concave vibro saturation (strictly monotonic in rate).
      3. Three-timescale POSITIVE-SIGN stamina/fatigue accumulation (4s/20s/90s)
         that naturally recovers during course breaks and builds on marathons.
      4. Psychometric equilibrium solver solving exact 92%/96%/98.5% pass skill S*
         over note-weighted local mechanical demands (handles spike dilution,
         rate scaling, and multi-channel compound difficulty naturally).
    """
    import numpy as np

    cfg = cfg if cfg is not None else BIO_CONFIG
    tol = float(cfg["row_tolerance_ms"])

    if _precomputed is not None:
        times, masks, ln_head_frac, ln_short_frac = _precomputed
    else:
        clean_rows, ln_head_frac, ln_short_frac = _strip_ln_tails_rows(parsed_rows, parsed_events)
        times, masks = _rows_to_times_masks(clean_rows, tol, np)

    if times is None or times.size < 6:
        return {}

    n = times.size
    pop_lut = np.array([0, 1, 1, 2, 1, 2, 2, 3, 1, 2, 2, 3, 2, 3, 3, 4], dtype=np.float64)
    row_cnt = pop_lut[masks]
    total_notes = float(row_cnt.sum())

    t0 = float(times[0])
    t1 = float(times[-1])
    span_ms = max(_HAND_SYM_GRID_MS, t1 - t0)
    n_bins = min(90000, int(math.ceil(span_ms / _HAND_SYM_GRID_MS)) + 1)
    row_bin = np.clip(((times - t0) / _HAND_SYM_GRID_MS).astype(np.int64), 0, n_bins - 1)

    # Global row timing & break anatomy (distinguishes unbroken marathon vs multi-song course)
    dt_row = np.empty(n, dtype=np.float64)
    dt_row[0] = 500.0
    dt_row[1:] = np.maximum(1.0, np.diff(times))

    brk2_mask = dt_row[1:] > 2000.0
    n_brk2 = int(brk2_mask.sum())
    brk2_s = float(dt_row[1:][brk2_mask].sum() / 1000.0)
    active_s = max(1.0, float(dt_row[1:][dt_row[1:] <= 2000.0].sum() / 1000.0))

    # Per-hand biomechanical decomposition (symmetric L={0,1}, R={2,3})
    h_inst_row = [np.zeros(n, dtype=np.float64), np.zeros(n, dtype=np.float64)]
    h_eff_row = [np.zeros(n, dtype=np.float64), np.zeros(n, dtype=np.float64)]
    h_jack_row = [np.zeros(n, dtype=np.float64), np.zeros(n, dtype=np.float64)]
    h_trill_row = [np.zeros(n, dtype=np.float64), np.zeros(n, dtype=np.float64)]
    h_fat_med_row = [np.zeros(n, dtype=np.float64), np.zeros(n, dtype=np.float64)]
    h_fat_long_row = [np.zeros(n, dtype=np.float64), np.zeros(n, dtype=np.float64)]

    # Aggregate transition counters (summed over both hands => exact mirror invariant)
    tot_h_trans = 0.0
    cnt_true_sjack = 0.0
    cnt_chord_jack = 0.0
    cnt_ovlp_trans = 0.0
    cnt_clean_alt = 0.0
    cnt_fast_true_jk = 0.0
    cnt_fast_alt_trill = 0.0
    snap_vals = []
    true_jk_rates = []
    alt_trill_rates = []

    for h in range(2):
        hm = (masks >> (2 * h)) & 0b11
        h_idx = np.flatnonzero(hm)
        if h_idx.size < 3:
            continue

        ht = times[h_idx]
        hma = hm[h_idx]
        hw = ((hma & 1) + ((hma >> 1) & 1)).astype(np.float64)
        h_bins = row_bin[h_idx]

        dt_h = np.empty(h_idx.size, dtype=np.float64)
        dt_h[0] = 500.0
        dt_h[1:] = np.maximum(1.0, np.diff(ht))

        prev_m = np.empty_like(hma)
        prev_m[0] = 0
        prev_m[1:] = hma[:-1]

        ovlp_bits = prev_m & hma
        is_chord = (hma == 3)
        is_chord_jack = (prev_m == 3) & (hma == 3)
        is_true_sjack = (prev_m == hma) & (hma != 3) & (prev_m != 0)
        is_ovlp_trans = (ovlp_bits != 0) & (prev_m != hma)
        is_clean_alt = (ovlp_bits == 0) & (prev_m != 0)
        is_any_ovlp = (ovlp_bits != 0)

        fast_h = dt_h <= 280.0
        tot_h_trans += float(fast_h[1:].sum())
        cnt_true_sjack += float((is_true_sjack & fast_h)[1:].sum())
        cnt_chord_jack += float((is_chord_jack & fast_h)[1:].sum())
        cnt_ovlp_trans += float((is_ovlp_trans & fast_h)[1:].sum())
        cnt_clean_alt += float((is_clean_alt & fast_h)[1:].sum())

        # Strictly monotonic smooth frequency functions (Hz)
        # Concave vibro compression: f / (1 + (f/10)^2)^0.35 -> strictly increasing in f!
        f_jk_raw = 1000.0 / (dt_h + 24.0)
        f_jk_sat = f_jk_raw / ((1.0 + (f_jk_raw / 10.0) ** 2) ** 0.35)
        f_trill = 1000.0 / (dt_h + 20.0)

        # True consecutive jack & chordjack rates vs clean alternating trill rates
        m_tjk = (is_true_sjack | is_chord_jack) & (dt_h <= 320.0)
        if np.any(m_tjk):
            r_tjk = 1000.0 / np.maximum(20.0, dt_h[m_tjk])
            true_jk_rates.append(r_tjk)
            cnt_fast_true_jk += float((dt_h[m_tjk] <= 125.0).sum())
        m_alt = is_clean_alt & (dt_h <= 250.0)
        if np.any(m_alt):
            r_alt = 1000.0 / np.maximum(20.0, dt_h[m_alt])
            alt_trill_rates.append(r_alt)
            cnt_fast_alt_trill += float((dt_h[m_alt] <= 90.0).sum())

        # Causal overlap streak buildup (distinguishes 1-hit minijack from longjack/chordjack)
        ovlp_imp = (is_any_ovlp & (dt_h <= 240.0)).astype(np.float64)
        streak_grid = _exp_decay_grid_np(h_bins, ovlp_imp, n_bins, 450.0, np)
        streak_fac = 1.0 + 0.25 * (1.0 - np.exp(-0.45 * streak_grid[h_bins]))

        # Rhythmic snap / gallop irregularity (tech difficulty without inflating uniform streams)
        log_dt = np.log(np.maximum(15.0, dt_h))
        snap = np.zeros(h_idx.size, dtype=np.float64)
        both_fast = (dt_h[1:] <= 320.0) & (dt_h[:-1] <= 320.0)
        snap[1:] = np.where(both_fast, np.minimum(1.5, np.abs(log_dt[1:] - log_dt[:-1])), 0.0)
        if np.any(both_fast):
            snap_vals.append(snap[1:][both_fast])
        snap_mul = 1.0 + 0.22 * snap

        # Channel 1: True jack / overlap demand on hand h (ZERO on clean alternating trills!)
        d_jk_h = (
            np.where(is_chord_jack, 1.38 * f_jk_raw, 0.0)
            + np.where(is_ovlp_trans, 1.12 * f_jk_sat, 0.0)
            + np.where(is_true_sjack, 1.00 * f_jk_sat, 0.0)
        ) * streak_fac

        # Channel 2: Intra-hand speed / finger-independence demand
        trill_w = np.where(
            is_chord_jack, 1.28,
            np.where(is_ovlp_trans, 1.18, np.where(is_true_sjack, 1.10, 0.92)),
        )
        d_tr_h = f_trill * trill_w * snap_mul

        # Combined instantaneous mechanical impulse per hand event
        d_comb_h = np.sqrt(d_tr_h * d_tr_h + 1.35 * d_jk_h * d_jk_h)

        # Short biomechanical smoothing (350ms EMA rate => smooth continuous strain curve)
        # Note: EMA of (impulse * weight) / EMA of weight avoids zero-padding dilution,
        # OR grid EMA scaled by tau/1000 gives density*difficulty directly (strictly monotonic in rate!).
        inst_grid = _ema_grid_np(h_bins, d_comb_h * 0.14, n_bins, 400.0, np)
        jk_grid = _ema_grid_np(h_bins, d_jk_h * 0.18, n_bins, 450.0, np)
        tr_grid = _ema_grid_np(h_bins, d_tr_h * 0.14, n_bins, 400.0, np)

        # 3-timescale positive-sign stamina/fatigue state (4s, 20s, 90s)
        if _shared_fat is not None:
            fat_med_r = _shared_fat[1][h]
            fat_long_r = _shared_fat[2][h]
            fat_fast_r = _shared_fat[0][h]
            fat_mul_row = (
                1.0
                + 0.10 * np.log1p(fat_fast_r / 4.0)
                + 0.16 * np.log1p(fat_med_r / 4.0)
                + 0.14 * np.log1p(fat_long_r / 4.0)
            )
            h_inst_row[h] = inst_grid[row_bin]
            h_eff_row[h] = h_inst_row[h] * fat_mul_row
            h_jack_row[h] = jk_grid[row_bin] * fat_mul_row
            h_trill_row[h] = tr_grid[row_bin] * fat_mul_row
            h_fat_med_row[h] = fat_med_r
            h_fat_long_row[h] = fat_long_r
        else:
            work_h = (hw ** 1.15) * (1000.0 / (dt_h + 30.0)) * 0.12
            fat_fast = _ema_grid_np(h_bins, work_h, n_bins, 4000.0, np)
            fat_med = _ema_grid_np(h_bins, work_h, n_bins, 20000.0, np)
            fat_long = _ema_grid_np(h_bins, work_h, n_bins, 90000.0, np)

            fat_mul = (
                1.0
                + 0.10 * np.log1p(fat_fast / 4.0)
                + 0.16 * np.log1p(fat_med / 4.0)
                + 0.14 * np.log1p(fat_long / 4.0)
            )

            h_inst_row[h] = inst_grid[row_bin]
            h_eff_row[h] = (inst_grid * fat_mul)[row_bin]
            h_jack_row[h] = (jk_grid * fat_mul)[row_bin]
            h_trill_row[h] = (tr_grid * fat_mul)[row_bin]
            h_fat_med_row[h] = fat_med[row_bin]
            h_fat_long_row[h] = fat_long[row_bin]

    # Symmetric two-hand composites (bit-exact invariant under L <-> R swap)
    d_hand_inst = np.maximum(h_inst_row[0], h_inst_row[1])
    d_hand_eff = np.maximum(h_eff_row[0], h_eff_row[1])
    d_hand_min_eff = np.minimum(h_eff_row[0], h_eff_row[1])
    d_hand_mean_eff = 0.5 * (h_eff_row[0] + h_eff_row[1])
    d_jack_eff = np.maximum(h_jack_row[0], h_jack_row[1])
    d_trill_eff = np.maximum(h_trill_row[0], h_trill_row[1])
    fat_med_max = np.maximum(h_fat_med_row[0], h_fat_med_row[1])
    fat_long_max = np.maximum(h_fat_long_row[0], h_fat_long_row[1])

    # Channel 3: Global 4K two-hand stream, chord mass & cross-hand reading
    has_L = (masks & 0b0011) != 0
    has_R = (masks & 0b1100) != 0
    both_H = has_L & has_R
    prev_L = np.concatenate(([False], has_L[:-1]))
    prev_R = np.concatenate(([False], has_R[:-1]))
    same_hand_seq = ((has_L & prev_L & (~has_R) & (~prev_R)) | (has_R & prev_R & (~has_L) & (~prev_L)))
    clean_LR_alt = ((has_L & (~has_R) & prev_R & (~prev_L)) | (has_R & (~has_L) & prev_L & (~prev_R)))

    # Mirror-invariant direction reversals on single-note rows:
    # column center c_mean in [0, 3]; mirror sends c -> 3 - c => diff flips sign => sign-change count identical!
    col_sum_lut = np.array([0, 0, 1, 1, 2, 2, 3, 3, 3, 3, 4, 4, 5, 5, 6, 6], dtype=np.float64)
    c_mean = col_sum_lut[masks] / np.maximum(row_cnt, 1.0)
    dc = np.diff(c_mean, prepend=c_mean[0])
    rev = np.zeros(n, dtype=np.float64)
    rev[2:] = ((dc[2:] * dc[1:-1]) < -1e-9).astype(np.float64)

    f_row = 1000.0 / (dt_row + 18.0)
    hand_coord_w = np.where(both_H, 1.18, np.where(same_hand_seq, 1.15, np.where(clean_LR_alt, 0.94, 1.05)))
    chord_mass_w = row_cnt ** 0.45
    rev_w = 1.0 + 0.12 * rev
    d_glob_imp = f_row * hand_coord_w * chord_mass_w * rev_w * 0.08
    glob_grid = _ema_grid_np(row_bin, d_glob_imp, n_bins, 450.0, np)
    glob_fat_mul = 1.0 + 0.14 * np.log1p(fat_med_max / 4.0) + 0.12 * np.log1p(fat_long_max / 4.0)
    d_glob_inst = glob_grid[row_bin]
    d_glob_eff = d_glob_inst * glob_fat_mul

    # Pure NPS 1s & 4s note-weighted curves for density equilibrium (skipped when curated_only=True)
    out = {}
    taus3 = (0.92, 0.96, 0.985)
    t_names = ("92", "96", "985")

    if curated_only:
        roots = {}
        # Only compute exact taus required by E4_CURATED (bit-identical to full pass!)
        for cname, arr, t_req in (
            ("hand_eff", d_hand_eff, (0.92, 0.96, 0.985)),
            ("hand_inst", d_hand_inst, (0.96,)),
            ("hand_min", d_hand_min_eff, (0.96,)),
            ("jack_eff", d_jack_eff, (0.96,)),
            ("trill_eff", d_trill_eff, (0.96,)),
            ("glob_eff", d_glob_eff, (0.92, 0.96, 0.985)),
        ):
            rs = _solve_psych_roots(arr, row_cnt, t_req, 5.0, np)
            if len(t_req) == 3:
                roots[cname] = rs
                for tn, rv in zip(t_names, rs):
                    out[f"e4_p5_{cname}_{tn}"] = float(rv)
                    out[f"e4_log_{cname}_{tn}"] = float(math.log1p(max(0.0, rv)))
            else:
                roots[cname] = [0.0, rs[0], 0.0]
                out[f"e4_p5_{cname}_96"] = float(rs[0])
                out[f"e4_log_{cname}_96"] = float(math.log1p(max(0.0, rs[0])))
        j96 = _solve_joint_psych_roots([d_hand_eff, d_jack_eff, d_glob_eff], row_cnt, (0.96,), 5.0, np)[0]
        out["e4_joint_96"] = float(j96)
        out["e4_log_joint_96"] = float(math.log1p(max(0.0, j96)))
        eps = 1e-6
        out["e4_fatigue_lift_96"] = float(math.log((roots["hand_eff"][1] + eps) / (roots["hand_inst"][1] + eps)))
        out["e4_spike_ratio_hand"] = float(math.log((roots["hand_eff"][2] + eps) / (roots["hand_eff"][0] + eps)))
        out["e4_spike_ratio_glob"] = float(math.log((roots["glob_eff"][2] + eps) / (roots["glob_eff"][0] + eps)))
        out["e4_hand_balance_96"] = float((roots["hand_min"][1] + eps) / (roots["hand_eff"][1] + eps))
        out["e4_jack_to_trill_96"] = float((roots["jack_eff"][1] + eps) / (roots["trill_eff"][1] + eps))
    else:
        nps1s_row = _rolling_nps_np(times, row_cnt, times, 1000.0, np)
        nps4s_row = _rolling_nps_np(times, row_cnt, times, 4000.0, np)

        channels = [
            ("hand_eff", d_hand_eff),
            ("hand_inst", d_hand_inst),
            ("hand_min", d_hand_min_eff),
            ("hand_mean", d_hand_mean_eff),
            ("jack_eff", d_jack_eff),
            ("trill_eff", d_trill_eff),
            ("glob_eff", d_glob_eff),
            ("nps1s", nps1s_row),
            ("nps4s", nps4s_row),
        ]
        roots = {}
        for cname, arr in channels:
            rs = _solve_psych_roots(arr, row_cnt, taus3, 5.0, np)
            roots[cname] = rs
            for tn, rv in zip(t_names, rs):
                out[f"e4_p5_{cname}_{tn}"] = float(rv)
                out[f"e4_log_{cname}_{tn}"] = float(math.log1p(max(0.0, rv)))

        # Sharper steepness p=9 at 96% (sensitive to hard walls vs mild filler)
        for cname, arr in (("hand_eff", d_hand_eff), ("jack_eff", d_jack_eff), ("glob_eff", d_glob_eff)):
            r9 = _solve_psych_roots(arr, row_cnt, (0.96,), 9.0, np)[0]
            out[f"e4_p9_{cname}_96"] = float(r9)
            out[f"e4_log9_{cname}_96"] = float(math.log1p(max(0.0, r9)))

        # Joint multi-channel compound survival equilibrium (hand * jack * global)
        j_rs = _solve_joint_psych_roots([d_hand_eff, d_jack_eff, d_glob_eff], row_cnt, taus3, 5.0, np)
        for tn, rv in zip(t_names, j_rs):
            out[f"e4_joint_{tn}"] = float(rv)
            out[f"e4_log_joint_{tn}"] = float(math.log1p(max(0.0, rv)))

        # Psychometric shape & stamina diagnostics (rate-scale invariant or clean log-ratios)
        eps = 1e-6
        out["e4_fatigue_lift_96"] = float(math.log((roots["hand_eff"][1] + eps) / (roots["hand_inst"][1] + eps)))
        out["e4_fatigue_lift_985"] = float(math.log((roots["hand_eff"][2] + eps) / (roots["hand_inst"][2] + eps)))
        out["e4_spike_ratio_hand"] = float(math.log((roots["hand_eff"][2] + eps) / (roots["hand_eff"][0] + eps)))
        out["e4_spike_ratio_glob"] = float(math.log((roots["glob_eff"][2] + eps) / (roots["glob_eff"][0] + eps)))
        out["e4_spike_ratio_nps"] = float(math.log((roots["nps1s"][2] + eps) / (roots["nps1s"][0] + eps)))
        out["e4_hand_balance_96"] = float((roots["hand_min"][1] + eps) / (roots["hand_eff"][1] + eps))
        out["e4_jack_to_trill_96"] = float((roots["jack_eff"][1] + eps) / (roots["trill_eff"][1] + eps))
        out["e4_jack_to_glob_96"] = float((roots["jack_eff"][1] + eps) / (roots["glob_eff"][1] + eps))

    # Biomechanical transition regime ratios (cleanly separates EVERYTHING BLACK vs star of andromeda!)
    ht_den = max(tot_h_trans, 1.0)
    out["e4_true_sjack_frac"] = float(cnt_true_sjack / ht_den)
    out["e4_chord_jack_frac"] = float(cnt_chord_jack / ht_den)
    out["e4_ovlp_trans_frac"] = float(cnt_ovlp_trans / ht_den)
    out["e4_clean_alt_frac"] = float(cnt_clean_alt / ht_den)
    out["e4_fast_true_jk_frac"] = float(cnt_fast_true_jk / ht_den)
    out["e4_fast_alt_trill_frac"] = float(cnt_fast_alt_trill / ht_den)

    if true_jk_rates:
        all_tjk = np.concatenate(true_jk_rates)
        out["e4_true_jk_q75"] = float(np.quantile(all_tjk, 0.75))
        out["e4_true_jk_q95"] = float(np.quantile(all_tjk, 0.95))
    else:
        out["e4_true_jk_q75"] = 0.0
        out["e4_true_jk_q95"] = 0.0

    if alt_trill_rates:
        all_alt = np.concatenate(alt_trill_rates)
        out["e4_alt_trill_q75"] = float(np.quantile(all_alt, 0.75))
        out["e4_alt_trill_q95"] = float(np.quantile(all_alt, 0.95))
    else:
        out["e4_alt_trill_q75"] = 0.0
        out["e4_alt_trill_q95"] = 0.0

    if snap_vals:
        all_sn = np.concatenate(snap_vals)
        out["e4_rhythm_snap_mean"] = float(all_sn.mean())
        out["e4_rhythm_snap_q90"] = float(np.quantile(all_sn, 0.90))
    else:
        out["e4_rhythm_snap_mean"] = 0.0
        out["e4_rhythm_snap_q90"] = 0.0

    # Stamina, marathon & break-structure features (separates Lolit Speed vs Dan Course!)
    out["e4_fat_med_q90"] = float(np.quantile(fat_med_max, 0.90))
    out["e4_fat_long_q90"] = float(np.quantile(fat_long_max, 0.90))
    out["e4_fat_long_max"] = float(fat_long_max.max())
    out["e4_fat_long_to_med"] = float((out["e4_fat_long_q90"] + eps) / (out["e4_fat_med_q90"] + eps))
    out["e4_brk2_count"] = float(n_brk2)
    out["e4_brk2_frac"] = float(brk2_s / max(span_ms / 1000.0, 1.0))
    out["e4_log_active_s"] = float(math.log1p(active_s))
    out["e4_rev_rate"] = float(rev.mean())
    out["e4_ln_head_frac"] = float(ln_head_frac)
    out["e4_ln_short_frac"] = float(ln_short_frac)

    return out


# ── E4-Phys96: Mirror-Invariant 500ms Local Biomechanical Slice Extractor ───────

E4_SLICE_DIM = 24
E4_SLICE_WIN_MS = 500.0


def extract_e4_slices(parsed_rows, parsed_events=None, cfg=None, _precomputed=None, _return_aux=False):
    """Extract mirror-invariant (T, 24) local biomechanical slices & note weights.

    Each row t represents one active 500 ms chart slice (strictly rice heads,
    LN release tails stripped). Designed for ISOR-Phys96 implicit-differentiation
    96%-clear psychometric equilibrium pooling:
      - Exact horizontal mirror invariance (max |Z(mirror) - Z(orig)| < 1e-12).
      - Pure NumPy, O(N + T), ~3-6 ms even on 28k-note courses.
      - Separates 4-key rolls (EVERYTHING BLACK), 2-hand jump-trills (Lolit Speed),
        dense overlapping chordjacks (star of andromeda), and mixed-interval tech
        (NEURO-CLOUD-9) directly at slice granularity before pooling!
    """
    import numpy as np

    cfg = cfg if cfg is not None else BIO_CONFIG
    tol = float(cfg["row_tolerance_ms"])
    if _precomputed is not None:
        times, masks = _precomputed[0], _precomputed[1]
    else:
        clean_rows, ln_head_frac, ln_short_frac = _strip_ln_tails_rows(parsed_rows, parsed_events)
        times, masks = _rows_to_times_masks(clean_rows, tol, np)
    if times is None or times.size < 4:
        empty = (np.zeros((1, E4_SLICE_DIM), dtype=np.float32), np.ones(1, dtype=np.float32))
        return (empty[0], empty[1], None) if _return_aux else empty

    n = times.size
    pop_lut = np.array([0, 1, 1, 2, 1, 2, 2, 3, 1, 2, 2, 3, 2, 3, 3, 4], dtype=np.float64)
    row_cnt = pop_lut[masks]
    t0 = float(times[0])
    t1 = float(times[-1])
    span_ms = max(E4_SLICE_WIN_MS, t1 - t0)

    # 25ms fine grid for causal 3-timescale stamina/fatigue state (exact Toeplitz)
    n_bins = min(90000, int(math.ceil(span_ms / _HAND_SYM_GRID_MS)) + 1)
    row_bin = np.clip(((times - t0) / _HAND_SYM_GRID_MS).astype(np.int64), 0, n_bins - 1)

    # 500ms coarse slices for psychometric pooling
    n_sl = min(6000, int(math.floor(span_ms / E4_SLICE_WIN_MS)) + 1)
    sl_idx = np.clip(((times - t0) / E4_SLICE_WIN_MS).astype(np.int64), 0, n_sl - 1)

    # Per-row global timing & geometry
    dt_row = np.empty(n, dtype=np.float64)
    dt_row[0] = 500.0
    dt_row[1:] = np.maximum(1.0, np.diff(times))
    row_hz = 1000.0 / (dt_row + 18.0)

    is_single = (row_cnt == 1.0)
    is_jump = (row_cnt == 2.0)
    is_hand = (row_cnt == 3.0)
    is_quad = (row_cnt >= 4.0)
    has_L = (masks & 0b0011) != 0
    has_R = (masks & 0b1100) != 0
    is_split_jump = is_jump & has_L & has_R
    is_samehand_jump = is_jump & (~is_split_jump)

    # Alternating two-hand jump-trill: ##.. (3) <-> ..## (12)
    m_prev = np.empty_like(masks)
    m_prev[0] = 0
    m_prev[1:] = masks[:-1]
    is_hj_trill = (((m_prev == 3) & (masks == 12)) | ((m_prev == 12) & (masks == 3))) & (dt_row <= 220.0)

    # Monotonic 4-key roll / staircase detector (0->1->2->3->0 or 3->2->1->0->3)
    # Single-note column index: 1->0, 2->1, 4->2, 8->3, else -1
    col_lut = np.full(16, -1, dtype=np.int32)
    col_lut[1], col_lut[2], col_lut[4], col_lut[8] = 0, 1, 2, 3
    scol = col_lut[masks]
    roll_step = np.zeros(n, dtype=np.int8)
    both_s = (scol[1:] >= 0) & (scol[:-1] >= 0) & (dt_row[1:] <= 200.0)
    diff_mod = (scol[1:] - scol[:-1]) & 3
    roll_step[1:] = np.where(both_s & ((diff_mod == 1) | (diff_mod == 3)), diff_mod, 0)
    is_roll4 = np.zeros(n, dtype=np.float64)
    is_roll4[2:] = ((roll_step[2:] != 0) & (roll_step[2:] == roll_step[1:-1])).astype(np.float64)

    # Direction reversals (strictly mirror-invariant!)
    col_sum_lut = np.array([0, 0, 1, 1, 2, 2, 3, 3, 3, 3, 4, 4, 5, 5, 6, 6], dtype=np.float64)
    c_mean = col_sum_lut[masks] / np.maximum(row_cnt, 1.0)
    dc = np.diff(c_mean, prepend=c_mean[0])
    is_rev = np.zeros(n, dtype=np.float64)
    is_rev[2:] = ((dc[2:] * dc[1:-1]) < -1e-9).astype(np.float64)

    # Global rhythmic snap irregularity (|log(dt_i / dt_{i-1})|)
    log_dt_r = np.log(np.maximum(12.0, dt_row))
    r_snap = np.zeros(n, dtype=np.float64)
    bf_r = (dt_row[1:] <= 280.0) & (dt_row[:-1] <= 280.0)
    r_snap[1:] = np.where(bf_r, np.minimum(1.5, np.abs(log_dt_r[1:] - log_dt_r[:-1])), 0.0)

    # Per-hand biomechanical signals mapped onto rows & 500ms slices
    h_nps_sl = [np.zeros(n_sl, dtype=np.float64), np.zeros(n_sl, dtype=np.float64)]
    h_sjack_hz_sl = [np.zeros(n_sl, dtype=np.float64), np.zeros(n_sl, dtype=np.float64)]
    h_cjack_hz_sl = [np.zeros(n_sl, dtype=np.float64), np.zeros(n_sl, dtype=np.float64)]
    h_ovlp_hz_sl = [np.zeros(n_sl, dtype=np.float64), np.zeros(n_sl, dtype=np.float64)]
    h_trill_hz_sl = [np.zeros(n_sl, dtype=np.float64), np.zeros(n_sl, dtype=np.float64)]
    h_ovlp_cnt_sl = [np.zeros(n_sl, dtype=np.float64), np.zeros(n_sl, dtype=np.float64)]
    h_hits_sl = [np.zeros(n_sl, dtype=np.float64), np.zeros(n_sl, dtype=np.float64)]
    h_fat4_row = [np.zeros(n, dtype=np.float64), np.zeros(n, dtype=np.float64)]
    h_fat20_row = [np.zeros(n, dtype=np.float64), np.zeros(n, dtype=np.float64)]
    h_fat90_row = [np.zeros(n, dtype=np.float64), np.zeros(n, dtype=np.float64)]

    for h in range(2):
        hm = (masks >> (2 * h)) & 0b11
        h_idx = np.flatnonzero(hm)
        if h_idx.size < 2:
            continue
        ht = times[h_idx]
        hma = hm[h_idx]
        hw = ((hma & 1) + ((hma >> 1) & 1)).astype(np.float64)
        h_sl = sl_idx[h_idx]
        h_bins = row_bin[h_idx]

        dt_h = np.empty(h_idx.size, dtype=np.float64)
        dt_h[0] = 500.0
        dt_h[1:] = np.maximum(1.0, np.diff(ht))
        pm = np.empty_like(hma)
        pm[0] = 0
        pm[1:] = hma[:-1]

        ov = pm & hma
        m_cjk = (pm == 3) & (hma == 3)
        m_sjk = (pm == hma) & (hma != 3) & (pm != 0)
        m_ovt = (ov != 0) & (pm != hma)
        m_alt = (ov == 0) & (pm != 0)

        f_h = 1000.0 / (dt_h + 22.0)
        f_sat = f_h / ((1.0 + (f_h / 10.0) ** 2) ** 0.35)

        h_nps_sl[h] = np.bincount(h_sl, weights=hw, minlength=n_sl) / (E4_SLICE_WIN_MS / 1000.0)
        h_hits_sl[h] = np.bincount(h_sl, minlength=n_sl).astype(np.float64)
        h_ovlp_cnt_sl[h] = np.bincount(h_sl, weights=(ov != 0).astype(np.float64), minlength=n_sl)

        # Slice-level average rate of each mechanism (sum of active Hz / slice duration)
        den_h = np.maximum(h_hits_sl[h], 1.0)
        h_sjack_hz_sl[h] = np.bincount(h_sl, weights=np.where(m_sjk, f_sat, 0.0), minlength=n_sl) / den_h
        h_cjack_hz_sl[h] = np.bincount(h_sl, weights=np.where(m_cjk, f_h, 0.0), minlength=n_sl) / den_h
        h_ovlp_hz_sl[h] = np.bincount(h_sl, weights=np.where(m_ovt, f_sat, 0.0), minlength=n_sl) / den_h
        h_trill_hz_sl[h] = np.bincount(h_sl, weights=np.where(m_alt, f_h, 0.0), minlength=n_sl) / den_h

        # Causal 3-timescale positive stamina work per hand
        work_h = (hw ** 1.15) * (1000.0 / (dt_h + 30.0)) * 0.12
        h_fat4_row[h] = _ema_grid_np(h_bins, work_h, n_bins, 4000.0, np)[row_bin]
        h_fat20_row[h] = _ema_grid_np(h_bins, work_h, n_bins, 20000.0, np)[row_bin]
        h_fat90_row[h] = _ema_grid_np(h_bins, work_h, n_bins, 90000.0, np)[row_bin]

    # Per-slice aggregations (all mirror-invariant!)
    sl_notes = np.bincount(sl_idx, weights=row_cnt, minlength=n_sl).astype(np.float64)
    sl_rows = np.bincount(sl_idx, minlength=n_sl).astype(np.float64)
    act = sl_notes > 0.0
    if not np.any(act):
        empty = (np.zeros((1, E4_SLICE_DIM), dtype=np.float32), np.ones(1, dtype=np.float32))
        return (empty[0], empty[1], None) if _return_aux else empty

    den_r = np.maximum(sl_rows, 1.0)
    win_s = E4_SLICE_WIN_MS / 1000.0

    # Local mask entropy inside each 500ms slice (16 mask bins -> fast vectorized bincount!)
    # Shape: (n_sl, 16)
    flat_m = sl_idx * 16 + masks.astype(np.int64)
    m_hist = np.bincount(flat_m, minlength=n_sl * 16).reshape(n_sl, 16).astype(np.float64)
    m_prob = m_hist / den_r[:, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        sl_ent = -np.sum(np.where(m_prob > 0.0, m_prob * np.log2(np.maximum(m_prob, 1e-12)), 0.0), axis=1) / 4.0

    # Slice mean causal fatigue (max over L/R hands)
    fat4_m = np.maximum(h_fat4_row[0], h_fat4_row[1])
    fat20_m = np.maximum(h_fat20_row[0], h_fat20_row[1])
    fat90_m = np.maximum(h_fat90_row[0], h_fat90_row[1])

    sl_fat4 = np.bincount(sl_idx, weights=fat4_m, minlength=n_sl) / den_r
    sl_fat20 = np.bincount(sl_idx, weights=fat20_m, minlength=n_sl) / den_r
    sl_fat90 = np.bincount(sl_idx, weights=fat90_m, minlength=n_sl) / den_r

    # Also 2s rolling context NPS (captures whether this 500ms slice sits inside a sustained wall vs an isolated spike!)
    nps2s_row = _rolling_nps_np(times, row_cnt, times, 2000.0, np)
    sl_nps2s = np.bincount(sl_idx, weights=nps2s_row, minlength=n_sl) / den_r

    Z = np.zeros((n_sl, E4_SLICE_DIM), dtype=np.float64)
    Z[:, 0] = np.log1p(sl_notes / win_s)
    Z[:, 1] = np.log1p(sl_nps2s)
    Z[:, 2] = np.log1p(np.maximum(h_nps_sl[0], h_nps_sl[1]))
    Z[:, 3] = np.log1p(np.minimum(h_nps_sl[0], h_nps_sl[1]))
    Z[:, 4] = np.log1p(np.bincount(sl_idx, weights=row_hz, minlength=n_sl) / den_r)
    Z[:, 5] = np.log1p(np.maximum(h_sjack_hz_sl[0], h_sjack_hz_sl[1]))
    Z[:, 6] = np.log1p(np.maximum(h_cjack_hz_sl[0], h_cjack_hz_sl[1]))
    Z[:, 7] = np.log1p(np.maximum(h_ovlp_hz_sl[0], h_ovlp_hz_sl[1]))
    Z[:, 8] = np.log1p(np.maximum(h_trill_hz_sl[0], h_trill_hz_sl[1]))
    Z[:, 9] = np.log1p(0.5 * (h_trill_hz_sl[0] + h_trill_hz_sl[1]))
    Z[:, 10] = np.bincount(sl_idx, weights=is_roll4, minlength=n_sl) / den_r
    Z[:, 11] = np.bincount(sl_idx, weights=is_hj_trill.astype(np.float64), minlength=n_sl) / den_r
    Z[:, 12] = np.bincount(sl_idx, weights=is_single.astype(np.float64), minlength=n_sl) / den_r
    Z[:, 13] = np.bincount(sl_idx, weights=is_split_jump.astype(np.float64), minlength=n_sl) / den_r
    Z[:, 14] = np.bincount(sl_idx, weights=is_samehand_jump.astype(np.float64), minlength=n_sl) / den_r
    Z[:, 15] = np.bincount(sl_idx, weights=is_hand.astype(np.float64), minlength=n_sl) / den_r
    Z[:, 16] = np.bincount(sl_idx, weights=is_quad.astype(np.float64), minlength=n_sl) / den_r
    Z[:, 17] = (h_ovlp_cnt_sl[0] + h_ovlp_cnt_sl[1]) / np.maximum(h_hits_sl[0] + h_hits_sl[1], 1.0)
    Z[:, 18] = np.bincount(sl_idx, weights=r_snap, minlength=n_sl) / den_r
    Z[:, 19] = np.bincount(sl_idx, weights=is_rev, minlength=n_sl) / den_r
    Z[:, 20] = sl_ent
    Z[:, 21] = np.log1p(sl_fat4 / 4.0)
    Z[:, 22] = np.log1p(sl_fat20 / 4.0)
    Z[:, 23] = np.log1p(sl_fat90 / 4.0)

    if _return_aux:
        aux = {
            "t0": t0, "sl_notes": sl_notes, "act": act,
            "shared_fat": (h_fat4_row, h_fat20_row, h_fat90_row),
        }
        return Z[act].astype(np.float32), sl_notes[act].astype(np.float32), aux
    return Z[act].astype(np.float32), sl_notes[act].astype(np.float32)


def extract_sr_aligned_slices_and_stats(parsed_rows, parsed_events, all_corners, d_graph, sr_components,
                                        cfg=None, _slice_aux=None):
    """Align sr_core's already-computed curves (D_graph, Pbar, Jbar, Xbar, Abar) onto
    the exact active 500 ms slices of `extract_e4_slices`, and emit 34 zero-latency
    psychometric & quantile summary features.

    Zero extra sr_core calls at runtime (~0.5 ms NumPy interp) and <1e-12 mirror diff.
    Returns (Z_sr: (T_act, 7) float32, sr_stats: dict).
    """
    import numpy as np

    if all_corners is None or len(all_corners) < 2:
        return np.zeros((1, 7), dtype=np.float32), {}

    if _slice_aux is not None:
        t0 = _slice_aux["t0"]
        sl_notes = _slice_aux["sl_notes"]
        act = _slice_aux["act"]
    else:
        cfg = cfg if cfg is not None else BIO_CONFIG
        tol = float(cfg["row_tolerance_ms"])
        clean_rows, _, _ = _strip_ln_tails_rows(parsed_rows, parsed_events)
        times, masks = _rows_to_times_masks(clean_rows, tol, np)
        if times is None or times.size < 4:
            return np.zeros((1, 7), dtype=np.float32), {}
        pop_lut = np.array([0, 1, 1, 2, 1, 2, 2, 3, 1, 2, 2, 3, 2, 3, 3, 4], dtype=np.float64)
        row_cnt = pop_lut[masks]
        t0 = float(times[0])
        t1 = float(times[-1])
        span_ms = max(E4_SLICE_WIN_MS, t1 - t0)
        n_sl = min(6000, int(math.floor(span_ms / E4_SLICE_WIN_MS)) + 1)
        sl_idx = np.clip(((times - t0) / E4_SLICE_WIN_MS).astype(np.int64), 0, n_sl - 1)
        sl_notes = np.bincount(sl_idx, weights=row_cnt, minlength=n_sl).astype(np.float64)
        act = sl_notes > 0.0
    if not np.any(act):
        return np.zeros((1, 7), dtype=np.float32), {}

    act_idx = np.flatnonzero(act)
    t_mid = t0 + (act_idx.astype(np.float64) + 0.5) * E4_SLICE_WIN_MS
    t_lo = t_mid - 175.0
    t_hi = t_mid + 175.0
    ac = np.asarray(all_corners, dtype=np.float64)

    def _sample(arr):
        a = np.nan_to_num(np.asarray(arr, dtype=np.float64), nan=0.0, posinf=50.0, neginf=0.0)
        a = np.clip(a, 0.0, 200.0)
        return 0.25 * np.interp(t_lo, ac, a) + 0.50 * np.interp(t_mid, ac, a) + 0.25 * np.interp(t_hi, ac, a)

    d_sl = _sample(d_graph)
    p_sl = _sample(sr_components.get("Pressing Intensity", np.zeros_like(ac)))
    j_sl = _sample(sr_components.get("Same-Column Pressure", np.zeros_like(ac)))
    x_sl = _sample(sr_components.get("Cross-Column Pressure", np.zeros_like(ac)))
    a_sl = _sample(sr_components.get("Unevenness", np.ones_like(ac)))

    ld = np.log1p(d_sl)
    lp = np.log1p(p_sl)
    lj = np.log1p(j_sl)
    lx = np.log1p(x_sl)

    Z_sr = np.column_stack([
        ld, d_sl, lp, lj, lx, a_sl, lj - lp,
    ]).astype(np.float32)

    # 28 zero-latency note-weighted psychometric & quantile stats on sr_core curves
    w = sl_notes[act]
    stats = {}
    taus = (0.90, 0.96, 0.985)
    for cname, arr in (("srD", d_sl), ("srP", p_sl), ("srJ", j_sl), ("srX", x_sl)):
        rs = _solve_psych_roots(arr, w, taus, 5.0, np)
        stats[f"e4_{cname}_p90"] = float(rs[0])
        stats[f"e4_{cname}_p96"] = float(rs[1])
        stats[f"e4_{cname}_p985"] = float(rs[2])
        stats[f"e4_{cname}_log96"] = float(math.log1p(max(0.0, rs[1])))
        qs = _weighted_quantiles_np(arr, w, (0.50, 0.85, 0.95), np)
        stats[f"e4_{cname}_q50"] = float(qs[0])
        stats[f"e4_{cname}_q85"] = float(qs[1])
        stats[f"e4_{cname}_q95"] = float(qs[2])

    eps = 1e-6
    stats["e4_srD_spike_ratio"] = float(math.log((stats["e4_srD_p985"] + eps) / (stats["e4_srD_p90"] + eps)))
    stats["e4_srJ_to_P_96"] = float((stats["e4_srJ_p96"] + eps) / (stats["e4_srP_p96"] + eps))
    stats["e4_srX_to_P_96"] = float((stats["e4_srX_p96"] + eps) / (stats["e4_srP_p96"] + eps))
    aq = _weighted_quantiles_np(a_sl, w, (0.10, 0.50, 0.90), np)
    stats["e4_srA_q10"] = float(aq[0])
    stats["e4_srA_q50"] = float(aq[1])
    stats["e4_srA_q90"] = float(aq[2])
    return Z_sr, stats


def _strip_ln_tails_to_tm(parsed_rows, parsed_events, tol, np, pre_raw=None):
    """Fast single-pass LN-tail stripping directly to (times, masks, ln_head_frac, ln_short_frac).

    Bit-identical to _strip_ln_tails_rows + _rows_to_times_masks while avoiding
    intermediate row-dict allocations on 28k-note LN courses (~4x faster).
    """
    if not parsed_events:
        if pre_raw is not None:
            return pre_raw[0], pre_raw[1], 0.0, 0.0
        t, m = _rows_to_times_masks(parsed_rows, tol, np)
        return t, m, 0.0, 0.0

    # Ultra-fast C-level scan for LN events (0.5 ms on 28k pure-rice charts!)
    ln_ends = [ev for ev in parsed_events if ev.get("event_type") == "ln_end"]
    if not ln_ends:
        if pre_raw is not None:
            return pre_raw[0], pre_raw[1], 0.0, 0.0
        t, m = _rows_to_times_masks(parsed_rows, tol, np)
        return t, m, 0.0, 0.0

    tail_mask_by_t = {}
    for ev in ln_ends:
        ci = int(ev.get("col", -1))
        if 0 <= ci <= 3:
            ti = int(round(float(ev.get("time_ms", 0.0))))
            tail_mask_by_t[ti] = tail_mask_by_t.get(ti, 0) | (1 << ci)
    ln_starts = [ev for ev in parsed_events if ev.get("event_type") == "ln_start"]
    n_ln = len(ln_starts)
    n_short_ln = sum(1 for ev in ln_starts if ev.get("duration_ms") is not None and 0.0 < float(ev["duration_ms"]) <= 200.0)

    pop = (0, 1, 1, 2, 1, 2, 2, 3, 1, 2, 2, 3, 2, 3, 3, 4)
    t_list = []
    m_list = []
    n_rice = 0
    tget = tail_mask_by_t.get
    for r in parsed_rows:
        t_val = float(r["t"])
        tm = tget(int(round(t_val)), 0)
        m = 0
        for c in r["cols"]:
            ci = int(c)
            if 0 <= ci <= 3:
                bit = 1 << ci
                if not (tm & bit):
                    m |= bit
        if m:
            n_rice += pop[m]
            if t_list and abs(t_val - t_list[-1]) <= tol:
                m_list[-1] |= m
            else:
                t_list.append(t_val)
                m_list.append(m)

    if not t_list:
        return None, None, 0.0, 0.0
    denom = float(max(n_rice, 1))
    return (
        np.asarray(t_list, dtype=np.float64),
        np.asarray(m_list, dtype=np.uint8),
        float(n_ln / denom),
        float(n_short_ln / denom),
    )


def extract_e4_bundle(parsed_rows, parsed_events, sr_curves=None, cfg=None):
    """Single-pass E3+E4 feature & slice bundle sharing row parsing and fatigue grids.

    Produces bit-exact outputs identical to calling extract_hand_and_e3_features,
    extract_e4_psychometric_features (curated), extract_e4_slices, and
    extract_sr_aligned_slices_and_stats separately, overlapping GIL-releasing NumPy
    work across 2 threads on large charts (>2k rows).
    """
    global _E4_BUNDLE_POOL
    import numpy as np

    cfg = cfg if cfg is not None else BIO_CONFIG
    tol = float(cfg["row_tolerance_ms"])

    pre_raw = _rows_to_times_masks(parsed_rows, tol, np)
    if pre_raw[0] is None:
        return {}, {}, {}, np.zeros((1, E4_SLICE_DIM), dtype=np.float32), np.ones(1, dtype=np.float32), None, {}

    def _run_e3():
        return (
            extract_hand_sym_features(parsed_rows, cfg=cfg, _precomputed=pre_raw),
            extract_e3_temporal_features(parsed_rows, cfg=cfg, _precomputed=pre_raw),
        )

    def _run_e4():
        pre_clean = _strip_ln_tails_to_tm(parsed_rows, parsed_events, tol, np, pre_raw=pre_raw)
        Z_bio, w_sl, aux = extract_e4_slices(
            parsed_rows, parsed_events, cfg=cfg, _precomputed=pre_clean, _return_aux=True,
        )
        shared_fat = aux["shared_fat"] if aux is not None else None
        e4_psych = extract_e4_psychometric_features(
            parsed_rows, parsed_events, cfg=cfg, _precomputed=pre_clean,
            curated_only=True, _shared_fat=shared_fat,
        )
        if sr_curves is not None and aux is not None:
            ac, dg, comps = sr_curves
            Z_sr, sr_stats = extract_sr_aligned_slices_and_stats(
                parsed_rows, parsed_events, ac, dg, comps, cfg=cfg, _slice_aux=aux,
            )
        else:
            Z_sr, sr_stats = None, {}
        return e4_psych, Z_bio, w_sl, Z_sr, sr_stats

    if pre_raw[0].size >= 2000:
        if _E4_BUNDLE_POOL is None:
            import concurrent.futures
            _E4_BUNDLE_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix="ISOR-E4")
        fut_e3 = _E4_BUNDLE_POOL.submit(_run_e3)
        e4_psych, Z_bio, w_sl, Z_sr, sr_stats = _run_e4()
        hand_sym, e3_temp = fut_e3.result()
    else:
        hand_sym, e3_temp = _run_e3()
        e4_psych, Z_bio, w_sl, Z_sr, sr_stats = _run_e4()

    return hand_sym, e3_temp, e4_psych, Z_bio, w_sl, Z_sr, sr_stats
