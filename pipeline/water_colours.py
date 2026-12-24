"""The colours of the campus water, as the viewer shows them.

`heroes/zz_water.py` finds water faces by these values and lifts them into `WATER_*` meshes, which ripple and flow
in the viewer. Use one of them for any new pond or fountain, and for nothing that is not water.
"""

# soft light blue for ponds, channels and the garden stream
WATER_HEX: dict[str, str] = {
    "shallow": "#8DBED2",
    "stream": "#74AAC4",
    "pond": "#6399B8",
    "pond_deep": "#568BAA",
}

# fountains and pool that were already blue: they keep their colour and only gain the ripples
BLUE_ALREADY_HEX: tuple[str, ...] = ("#8CD2E0", "#5FAAC7")
