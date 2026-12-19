"""Cell state constants and 8-neighbour geometry for the fire spread engine."""

from __future__ import annotations

import math

import numpy as np

# Cell states (uint8)
UNBURNED = np.uint8(0)
BURNING = np.uint8(1)
BURNED = np.uint8(2)
SUPPRESSED = np.uint8(3)  # wet / suppressed
FIREBREAK = np.uint8(4)
NON_FLAMMABLE = np.uint8(5)

STATE_NAMES = {
    int(UNBURNED): "unburned",
    int(BURNING): "burning",
    int(BURNED): "burned",
    int(SUPPRESSED): "suppressed",
    int(FIREBREAK): "firebreak",
    int(NON_FLAMMABLE): "non_flammable",
}

# 8-neighbour offsets (dr, dc) from source (burning) cell -> target cell.
# Array convention: row 0 = north (+dr goes south), col 0 = west (+dc goes east).
NEIGHBOR_OFFSETS: tuple[tuple[int, int], ...] = (
    (-1, 0),   # N
    (-1, 1),   # NE
    (0, 1),    # E
    (1, 1),    # SE
    (1, 0),    # S
    (1, -1),   # SW
    (0, -1),   # W
    (-1, -1),  # NW
)

NEIGHBOR_DIST_FACTOR = np.array(
    [math.hypot(dr, dc) for dr, dc in NEIGHBOR_OFFSETS],
    dtype=np.float32,
)

# Unit spread vector in (east, north) Cartesian coordinates: east = +dc, north = -dr
NEIGHBOR_EAST = np.array(
    [dc / math.hypot(dr, dc) for dr, dc in NEIGHBOR_OFFSETS],
    dtype=np.float32,
)
NEIGHBOR_NORTH = np.array(
    [-dr / math.hypot(dr, dc) for dr, dc in NEIGHBOR_OFFSETS],
    dtype=np.float32,
)
