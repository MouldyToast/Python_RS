"""Build the corner colours for the cache's floor underlays."""

from colorsys import rgb_to_hls
from itertools import accumulate

BLEND_RADIUS = 5


def underlay_components(rgb):
    red, green, blue = ((rgb >> shift & 255) / 256 for shift in (16, 8, 0))
    hue, lightness, saturation = rgb_to_hls(red, green, blue)
    # Cache hue is signed in the red-to-magenta sector.
    if red >= blue > green:
        hue -= 1
    multiplier = max(1, int(512 * saturation * min(lightness, 1 - lightness)))
    return int(hue * multiplier), int(saturation * 256), int(lightness * 256), multiplier, 1


def pack_hsl(hue, saturation, lightness):
    for threshold in (179, 192, 217, 243):
        if lightness > threshold:
            saturation //= 2
    return ((int(hue / 4) & 63) << 10) | ((saturation // 32) << 7) | (lightness // 2)


def blend_underlay_corners(size, material_at, components):
    """Blend a (size + 1) square of corners using surrounding underlay IDs."""
    radius = BLEND_RADIUS
    first = 1 - radius
    span = size + 2 * radius
    empty = (0, 0, 0, 0, 0)
    materials = [[material_at(x, z) for z in range(first, first + span)]
                 for x in range(first, first + span)]
    # Integral sums give each corner the same sliding window as TSPS:
    # [corner - radius + 1, corner + radius] on each axis.
    sums = [[[0] * (span + 1)] for _ in empty]
    for row in materials:
        values = [components.get(material, empty) for material in row]
        for table, channel in zip(sums, zip(*values)):
            table.append([0] + [above + partial for above, partial in
                                zip(table[-1][1:], accumulate(channel))])

    corners = []
    for x in range(size + 1):
        for z in range(size + 1):
            if materials[x - first][z - first] not in components:
                corners.append(None)
                continue
            end_x, end_z = x + 2 * radius, z + 2 * radius
            hue, sat, light, multiplier, count = (
                table[end_x][end_z] - table[end_x][z] - table[x][end_z] + table[x][z]
                for table in sums
            )
            corners.append(pack_hsl(int(256 * hue / multiplier), sat // count, light // count))
    return corners
