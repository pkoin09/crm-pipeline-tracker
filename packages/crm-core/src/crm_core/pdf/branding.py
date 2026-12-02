"""Shared brand colors for PDF generation, matching the kimkoins.me design system.

Colors are defined in OKLCH format matching the Tailwind config:
- Primary: magenta/pink hue (~320°)
- Brand: blue-purple hue (~237°)
- Base: cyan/teal hue (~198°) for backgrounds and surfaces
"""

# Brand colors (matching tailwind.css --brand-* values)
BRAND = {
    "50": (97.71, 0.0125, 236.62),
    "100": (95.14, 0.025, 236.82),
    "200": (90.14, 0.0555, 230.9),
    "300": (82.76, 0.1013, 230.32),
    "400": (75.35, 0.139, 232.66),
    "500": (68.47, 0.1479, 237.32),
    "600": (58.76, 0.1389, 241.97),
    "700": (50.0, 0.1193, 242.75),
    "800": (44.34, 0.1, 240.79),
    "900": (39.12, 0.0845, 240.88),
}

# Primary colors (magenta/pink - matching --primary-* values)
PRIMARY = {
    "200": (90.3, 0.0732, 319.62),
    "300": (83.3, 0.1322, 321.43),
    "500": (51.8, 0.2258, 323.95),
    "600": (51.8, 0.2258, 323.95),
    "700": (51.8, 0.2258, 323.95),
}

# Base colors (cyan/teal - matching --accent-* / --base-* values)
BASE = {
    "100": (99.0, 0.05, 198),
    "200": (90.0, 0.1, 198),
    "300": (80.0, 0.2, 198),
    "400": (72.0, 0.25, 198),
    "500": (67.0, 0.31, 198),
    "600": (50.0, 0.27, 198),
    "700": (35.0, 0.25, 198),
    "800": (25.0, 0.2, 198),
    "900": (13.0, 0.2, 198),
    "1000": (5.0, 0.1, 198),
}

# Semantic color aliases for easy use in templates
COLORS = {
    # Brand (blue-purple)
    "brand_50": BRAND["50"],
    "brand_100": BRAND["100"],
    "brand_200": BRAND["200"],
    "brand_300": BRAND["300"],
    "brand_400": BRAND["400"],
    "brand_500": BRAND["500"],
    "brand_600": BRAND["600"],
    "brand_700": BRAND["700"],
    "brand_800": BRAND["800"],
    "brand_900": BRAND["900"],
    "brand_ink": BRAND["700"],  # Default brand ink color

    # Primary (magenta/pink)
    "primary_200": PRIMARY["200"],
    "primary_300": PRIMARY["300"],
    "primary_500": PRIMARY["500"],
    "primary_600": PRIMARY["600"],
    "primary_700": PRIMARY["700"],

    # Base (cyan/teal)
    "base_100": BASE["100"],
    "base_200": BASE["200"],
    "base_300": BASE["300"],
    "base_400": BASE["400"],
    "base_500": BASE["500"],
    "base_600": BASE["600"],
    "base_700": BASE["700"],
    "base_800": BASE["800"],
    "base_900": BASE["900"],
    "base_1000": BASE["1000"],

    # Semantic
    "text_primary": BASE["800"],       # Dark text on light
    "text_secondary": BASE["700"],     # Muted text
    "text_muted": BASE["600"],         # More muted
    "text_inverse": BASE["100"],       # Light text on dark
    "bg_primary": BASE["100"],         # Light background
    "bg_secondary": BASE["200"],       # Card background
    "bg_tertiary": BASE["300"],        # Muted background
    "border_light": BASE["300"],       # Light borders
    "border_medium": BASE["400"],      # Medium borders
    "accent_brand": BRAND["500"],      # Brand accent
    "accent_primary": PRIMARY["700"],  # Primary accent
}


def oklch_to_rgb(l: float, c: float, h: float) -> tuple[int, int, int]:
    """Convert OKLCH to sRGB (0-255).

    OKLCH: L = lightness (0-1), C = chroma (0-0.4), H = hue (0-360°)
    """
    import math

    # OKLCH to OKLAB
    h_rad = math.radians(h)
    a = c * math.cos(h_rad)
    b = c * math.sin(h_rad)

    # OKLAB to linear sRGB
    l_ = l + 0.3963377774 * a + 0.2158037573 * b
    m_ = l - 0.1055613458 * a - 0.0638541728 * b
    s_ = l - 0.0894841775 * a - 1.2914855480 * b

    # Cube the components (OKLAB uses cube root)
    l_ = l_ ** 3
    m_ = m_ ** 3
    s_ = s_ ** 3

    # Linear sRGB to sRGB
    r = 4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_
    g = -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_
    b_ = -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_

    # Gamma correction
    def gamma_correct(x: float) -> float:
        if x <= 0.0031308:
            return 12.92 * x
        return 1.055 * (x ** (1/2.4)) - 0.055

    r = gamma_correct(r)
    g = gamma_correct(g)
    b_ = gamma_correct(b_)

    # Clamp and convert to 0-255
    return (
        max(0, min(255, int(round(r * 255)))),
        max(0, min(255, int(round(g * 255)))),
        max(0, min(255, int(round(b_ * 255)))),
    )


def oklch_to_hex(l: float, c: float, h: float) -> str:
    """Convert OKLCH to hex color string."""
    r, g, b = oklch_to_rgb(l, c, h)
    return f"#{r:02x}{g:02x}{b:02x}"


def get_color(name: str) -> str:
    """Get hex color by semantic name."""
    if name not in COLORS:
        raise ValueError(f"Unknown color: {name}")
    l, c, h = COLORS[name]
    return oklch_to_hex(l / 100.0, c, h)


def get_rgb(name: str) -> tuple[int, int, int]:
    """Get RGB tuple by semantic name."""
    if name not in COLORS:
        raise ValueError(f"Unknown color: {name}")
    l, c, h = COLORS[name]
    return oklch_to_rgb(l / 100.0, c, h)


# Pre-computed hex values for common colors (for use in fpdf2 which needs RGB)
BRAND_HEX = {k: oklch_to_hex(v[0]/100.0, v[1], v[2]) for k, v in BRAND.items()}
PRIMARY_HEX = {k: oklch_to_hex(v[0]/100.0, v[1], v[2]) for k, v in PRIMARY.items()}
BASE_HEX = {k: oklch_to_hex(v[0]/100.0, v[1], v[2]) for k, v in BASE.items()}