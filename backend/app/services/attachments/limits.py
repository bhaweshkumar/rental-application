"""Attachment limits (spec D4) and the built-in inspection template (spec D6)."""
MAX_FILE_BYTES = 15 * 1024 * 1024  # 15,728,640, checked on raw uploaded bytes
MAX_FILES_PER_DEAL = 25
MAX_DEAL_BYTES = 200 * 1024 * 1024  # 209,715,200, summed over stored size_bytes
MAX_ITEM_PHOTOS = 5
TEMPLATE_VERSION = "1"
# Item texts are the owner's to review [Assumption].
TEMPLATE: list[tuple[str, list[str]]] = [
    ("Exterior", ["Siding, paint and trim condition", "Windows and doors close and seal", "Grading slopes away from the house", "Driveway, walkways and steps"]),
    ("Roof", ["Shingles or surface condition", "Gutters and downspouts", "Flashing and chimney"]),
    ("Foundation", ["Cracks in foundation walls", "Signs of settling or moisture"]),
    ("Plumbing", ["Water pressure and leaks under sinks", "Water heater age and condition", "Main shutoff and visible supply lines"]),
    ("Electrical", ["Panel condition and labeling", "Outlets and switches work", "GFCI outlets in wet areas"]),
    ("HVAC", ["Furnace or heat source runs", "Air conditioning cools", "Filters and ductwork condition"]),
    ("Interior", ["Walls and ceilings (stains, cracks)", "Floors and flooring condition", "Kitchen appliances and cabinets", "Bathrooms: fixtures and ventilation"]),
    ("Safety", ["Smoke and carbon monoxide detectors", "Handrails and stair condition", "Signs of mold or pests"]),
]
