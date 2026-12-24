"""The variants: only the numbers that differ from beast.ORIGINAL."""

# Same 56 parts as the original. Only sizes, distances, curves and colors change.
SAME_PARTS = {
    "Small": dict(
        body_length=0.95, body_width=0.75, body_height=0.65, ride=0.42, wart_size=0.07,
        neck=0.05, neck_width=0.5, head_length=0.7, head_width=0.85, head_height=0.5, tusk=0.1,
        eye_size=0.36, eye_spread=0.75, stalk=0.02, leg_width=0.22, splay=0.22, knee=0.1,
        foot=0.36, claw=0.05, spine_length=0.16, spine_width=0.12, tail=0.6, tail_width=0.3,
        tail_lift=0.4, skin=(0.22, 0.36, 0.08), belly=(0.62, 0.58, 0.28)),
    "Fat": dict(
        body_length=2.7, body_width=3.0, body_height=2.3, body_taper=0.05, body_bend=0.4,
        body_ridges=0, ride=1.2, neck=-0.1, neck_width=1.5, head_length=1.0, head_width=2.0,
        head_height=0.8, head_taper=0.1, gape=0.25, tusk=0.2, eye_size=0.28, eye_spread=0.95,
        leg_width=0.6, splay=0.35, knee=0.0, foot=0.95, spine_length=0.2, tail=0.7,
        tail_width=0.9, wart_size=0.3, skin=(0.20, 0.15, 0.05), belly=(0.50, 0.36, 0.18)),
    "Runner": dict(
        body_length=2.1, body_width=0.85, body_height=0.85, body_bend=0.6, body_ridges=0, ride=1.9,
        pitch=0.15, neck=0.7, neck_width=0.42, head_length=1.35, head_width=0.65,
        head_height=0.42, head_taper=0.55, tusk=0.18, eye_size=0.24, stalk=0.0, leg_width=0.3,
        splay=0.5, knee=0.55, foot=0.6, wart_size=0.08, spine_length=0.35, spine_width=0.18,
        spine_lean=1.0, tail=2.4, tail_width=0.42, tail_lift=1.7, tail_bend=-0.6,
        skin=(0.30, 0.20, 0.05), belly=(0.55, 0.45, 0.25)),
    "Lurker": dict(
        body_length=3.2, body_width=2.3, body_height=0.6, body_bend=0.2, body_ridges=6,
        body_fill=2.5, body_taper=0.0, ride=0.5, pitch=0.0, neck=0.1, neck_width=0.8, head_pitch=0.12,
        head_length=2.2, head_width=1.15, head_height=0.42, head_taper=0.5, gape=0.2, tusk=0.28,
        eye_size=0.28, eye_spread=0.45, stalk=0.3, splay=0.9, knee=0.25, leg_width=0.36,
        foot=0.85, spine_length=0.25, spine_width=0.4, tail=2.6, tail_width=0.8, tail_bend=-0.2,
        tail_lift=0.15, wart_size=0.16, skin=(0.05, 0.10, 0.08), belly=(0.25, 0.30, 0.20)),
    "Elder": dict(
        body_length=2.4, body_width=1.4, body_height=1.3, body_bend=2.3, body_ridges=11,
        body_fill=2.5, ride=1.05, pitch=-0.15, neck=0.55, neck_width=0.5, head_length=1.1,
        head_width=1.0, head_height=0.65, head_pitch=-0.35, gape=0.35, tusk=0.6,
        eye_size=0.24, stalk=0.02, leg_width=0.32, knee=0.45, splay=0.6, foot=0.8, claw=0.35,
        spine_length=0.35, spine_width=0.2, tail=1.5, tail_width=0.45, wart_size=0.36,
        skin=(0.20, 0.23, 0.20), belly=(0.42, 0.40, 0.32), spike=(0.45, 0.40, 0.30),
        eye=(0.75, 0.80, 0.85)),
    "Hulk": dict(
        body_length=2.6, body_width=2.7, body_height=2.0, body_taper=-0.6, body_bend=0.8,
        body_ridges=4, body_fill=4.0, ride=1.75, pitch=0.45, neck=0.0, neck_width=1.0,
        head_length=0.8, head_width=0.85, head_height=0.6, head_taper=0.1, tusk=0.5,
        eye_size=0.2, stalk=0.0, leg_width=0.85, splay=0.8, knee=0.2, foot=1.1, claw=0.3,
        spine_length=0.45, spine_width=0.5, tail=0.8, tail_width=0.5,
        skin=(0.07, 0.13, 0.16), belly=(0.30, 0.33, 0.32)),
}

# Counts change too: how many legs, eyes, spines, and whether it has horns, a frill, a tail.
NEW_COUNTS = {
    "Spiky": dict(
        body_length=2.0, body_width=2.0, body_height=1.8, body_bend=0.3, body_ridges=0, ride=1.1,
        neck=-0.05, head_length=0.95, head_width=0.95, head_taper=0.5, eye_size=0.24, tusk=0.0,
        gape=0.15, spines=7, spine_rows=5, spine_length=1.1, spine_width=0.22, spine_lean=0.35,
        warts=0, leg_width=0.32, splay=0.3, knee=0.05, foot=0.5, tail=0.9, tail_width=0.35,
        skin=(0.20, 0.07, 0.05), belly=(0.45, 0.28, 0.16), spike=(0.75, 0.62, 0.38)),
    "Upright": dict(
        body_length=2.3, body_width=1.35, body_height=1.05, body_taper=-0.35, body_bend=0.7,
        body_ridges=0, pitch=1.15, ride=1.95, neck=0.15, neck_width=0.6, head_length=1.2,
        head_width=0.95, head_height=0.6, tusk=0.25, eye_size=0.26, arms=1.0, splay=0.75,
        knee=0.3, leg_width=0.42, foot=0.8, claw=0.45, spines=8, spine_length=0.4, warts=0,
        tail=2.0, tail_width=0.6, tail_lift=0.1, tail_bend=0.7, skin=(0.05, 0.20, 0.16),
        belly=(0.45, 0.50, 0.30)),
    "Crawler": dict(
        body_length=4.0, body_width=1.15, body_height=0.85, body_bend=0.5, body_taper=0.0,
        body_ridges=0, ride=0.85, pitch=0.0, leg_pairs=6, leg_width=0.2, splay=0.95, knee=0.6,
        foot=0.0, head_length=0.8, head_width=1.0, head_height=0.65, neck=0.0, tusk=0.55,
        eyes=6, eye_size=0.2, eye_spread=1.15, stalk=0.0, spines=0, warts=0, tail=0.0,
        horn=1.0, horn_spread=0.4, skin=(0.16, 0.05, 0.10), belly=(0.40, 0.25, 0.20)),
    "Serpent": dict(
        leg_pairs=0, body_length=2.6, body_width=0.95, body_height=0.95, body_taper=0.2,
        body_bend=-0.9, body_ridges=0, pitch=1.0, ride=1.5, neck=0.1, neck_width=0.7,
        head_length=1.3, head_width=0.9, head_height=0.5, gape=0.55, tusk=0.3, eye_size=0.24,
        frill=2.6, frill_lobes=7, spines=0, warts=0, tail=3.0, tail_width=0.95, tail_lift=0.3,
        tail_bend=-0.5, skin=(0.03, 0.14, 0.20), belly=(0.50, 0.50, 0.32),
        spike=(0.60, 0.16, 0.06)),
    "Gazer": dict(
        body_length=1.7, body_width=1.7, body_height=1.6, body_bend=0.0, body_ridges=0, ride=1.8,
        pitch=0.0, neck=-0.5, neck_width=1.0, head_length=0.9, head_width=1.3, head_height=1.1,
        gape=0.3, tusk=0.15, eyes=1, eye_size=1.0, stalk=0.75, leg_pairs=3, leg_width=0.22,
        splay=0.55, knee=0.7, foot=0.45, claw=0.0, spines=0, warts=16, wart_size=0.28, tail=0.0,
        skin=(0.20, 0.10, 0.24), belly=(0.55, 0.40, 0.50), eye=(0.85, 0.75, 0.10)),
    "Boss": dict(
        body_length=3.6, body_width=2.9, body_height=2.3, body_ridges=12, body_fill=3.0,
        body_taper=-0.2, ride=2.0, pitch=0.25, neck=0.35, neck_width=1.5, head_length=1.9,
        head_width=1.9, head_height=1.05, gape=0.6, tusk=0.9, eyes=4, eye_size=0.36,
        eye_spread=0.95, stalk=0.0, horn=1.7, horn_spread=1.2, horn_bend=1.3, frill=3.5,
        frill_lobes=11, leg_width=0.95, splay=0.85, knee=0.4, foot=1.45, claw=0.4, spines=7,
        spine_rows=3, spine_length=0.95, spine_width=0.45, warts=0, tail=3.0, tail_width=1.3,
        tail_lift=1.0, club=1.1, skin=(0.05, 0.07, 0.05), belly=(0.32, 0.20, 0.08),
        spike=(0.55, 0.12, 0.04), eye=(1.0, 0.25, 0.0)),
}
VARIANTS = {"Original": {}} | SAME_PARTS | NEW_COUNTS
