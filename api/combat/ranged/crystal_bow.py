"""Crystal weapon projectile definitions from TSPS ranged/CrystalBow.ts."""

INACTIVE_BOW_OF_FAERDHINEN = 25862
BOW_OF_FAERDHINEN = 25865

# The bows make their own arrows. Each entry is (travel, launch).
BOW_OF_FAERDHINEN_ARROWS = {
    BOW_OF_FAERDHINEN: (1887, 1888),
    27187: (1887, 1888),  # Bounty Hunter
    25867: (1922, 1923),
    25884: (1924, 1925),  # Ithell
    25886: (1926, 1927),  # Iorwerth
    25888: (1928, 1929),  # Trahaearn
    25890: (1930, 1931),  # Cadarn
    25892: (1932, 1933),  # Crwys
    25894: (1922, 1923),  # Meilyr uses the uncoloured arrow
    25896: (1934, 1935),  # Amlodd
    33021: (1922, 1923),  # Deadman
}
