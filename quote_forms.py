"""Service-detail questions copied from the hosted Jobber quote forms."""

HEAR_ABOUT = [
    "Existing Client",
    "Facebook",
    "Flyer",
    "Google",
    "Instagram",
    "Other",
    "Referral",
    "Vehicle Wrap",
]

PHOTO_FIELD = {
    "name": "photos",
    "label": "Share images of the work to be done",
    "type": "photos",
    "required": False,
}

FORMS = {
    "tv-mounting": {
        "jobber_form_id": "1419473",
        "fields": [
            {
                "name": "tv_count",
                "label": "How many TV's?",
                "type": "multi",
                "required": True,
                "options": ["1", "2", "3", "4+"],
            },
            {
                "name": "tv_size",
                "label": "TV Display Size",
                "type": "multi",
                "required": True,
                "options": ['Under 50"', '55"-65"', '70"-85"', '86"-98"+'],
            },
            {
                "name": "wall_material",
                "label": "Select the primary wall material where the TV will hang.",
                "type": "multi",
                "required": True,
                "options": [
                    "Standard Drywall (studs)",
                    "Drywall over metal studs",
                    "Tile/Porcelain/Ceramic",
                    "Stacked Stone/Stone Veneer",
                    "Not sure",
                ],
            },
            {
                "name": "install_location",
                "label": "Where is the TV being installed?",
                "type": "multi",
                "required": True,
                "options": [
                    "Standard (Eye level)",
                    "Above Fireplace",
                    "Corner Wall Mount",
                    "Outdoor/Patio Mount",
                    "Commercial/High Wall",
                ],
            },
            {
                "name": "secondary_devices",
                "label": "Check all secondary devices to be mounted or wired.",
                "type": "multi",
                "required": False,
                "options": [
                    "Soundbar Mounting (Under TV)",
                    "Hide Streaming Box (Apple TV / Roku / Cable Box behind TV)",
                    "Connect AV Receiver / Home Theater System",
                    "Samsung The Frame / One Connect Box Setup",
                    "None - TV Speakers Only",
                ],
            },
            {
                "name": "hide_cables",
                "label": "Do you want your cables ran behind the wall?",
                "type": "radio",
                "required": True,
                "options": ["Yes", "No"],
            },
            {
                "name": "mount_supply",
                "label": "Do you need us to supply a commercial-grade mount?",
                "type": "multi",
                "required": True,
                "options": [
                    "I already have my own mount",
                    "Supply fixed/low profile mount",
                    "Supply tilting mount",
                    "Supply Full-Motion / Articulating Mount",
                    "Supply Fireplace Drop-Down Mount (e.g., MantelMount)",
                ],
            },
            {
                "name": "tv_model",
                "label": "TV Brand and Model #",
                "type": "text",
                "required": False,
            },
            {
                "name": "tv_notes",
                "label": "Additional TV / Wall Notes",
                "type": "text",
                "required": False,
            },
            PHOTO_FIELD,
            {
                "name": "hear_about",
                "label": "How did you hear about us?",
                "type": "select",
                "required": False,
                "options": HEAR_ABOUT,
            },
            {
                "name": "media_console",
                "label": "Interested in a custom wood slat accent wall or floating media console?",
                "type": "radio",
                "required": False,
                "options": [
                    "Yes — tell me about custom media walls",
                    "Maybe — open to ideas",
                    "Just TV mounting for now",
                ],
            },
        ],
    },
    "media-walls": {
        "jobber_form_id": "5479468",
        "fields": [
            {
                "name": "project_info",
                "label": "Please provide as much information as you can",
                "type": "textarea",
                "required": True,
            },
            {
                "name": "wall_photo_note",
                "label": "Upload a photo of your wall (optional)",
                "type": "note",
                "required": False,
            },
            PHOTO_FIELD,
            {
                "name": "timeline",
                "label": "Target timeline",
                "type": "radio",
                "required": False,
                "options": [
                    "ASAP / Next 2 weeks",
                    "Within 30 days",
                    "1-3 months",
                    "Just exploring",
                ],
            },
            {
                "name": "package",
                "label": "Which media wall package are you interested in?",
                "type": "radio",
                "required": True,
                "options": [
                    "Signature Slat Accent Wall (Starting at $2,719)",
                    "Designer Floating Media Wall (Starting at $3,967)",
                    "Fireplace Media Wall Showcase (Starting at $5,223)",
                    "Not sure yet — help me choose",
                ],
            },
            {
                "name": "power_outlet",
                "label": "Is there an existing power outlet on that wall?",
                "type": "radio",
                "required": True,
                "options": ["Yes", "No (may need licensed electrician)", "Not sure"],
            },
            {
                "name": "tv_soundbar",
                "label": "TV size & soundbar? (e.g., 75\" TV + Sonos Arc)",
                "type": "text",
                "required": False,
            },
            {
                "name": "wall_size",
                "label": "Approximate wall width & ceiling height (e.g., 8 ft wide x 9 ft tall)",
                "type": "text",
                "required": False,
            },
            {
                "name": "hear_about",
                "label": "How did you hear about us?",
                "type": "select",
                "required": False,
                "options": HEAR_ABOUT,
            },
        ],
    },
    "speakers": {
        "jobber_form_id": "5479544",
        "fields": [
            {
                "name": "project_info",
                "label": "Please provide as much information as you can",
                "type": "textarea",
                "required": True,
            },
            {
                "name": "room_photo_note",
                "label": "Upload a photo of your room or equipment (optional)",
                "type": "note",
                "required": False,
            },
            PHOTO_FIELD,
            {
                "name": "hear_about",
                "label": "How did you hear about us?",
                "type": "select",
                "required": False,
                "options": HEAR_ABOUT,
            },
            {
                "name": "have_equipment",
                "label": "Do you already have the speakers, receiver, or mounts?",
                "type": "radio",
                "required": False,
                "options": [
                    "Yes, I have everything",
                    "I have some equipment",
                    "No, I'd like recommendations",
                ],
            },
            {
                "name": "installing",
                "label": "What are we installing?",
                "type": "multi",
                "required": False,
                "options": [
                    "Soundbar mounting",
                    "2-speaker stereo / bookshelf setup",
                    "5.1+ surround sound system",
                    "In-ceiling or in-wall speakers",
                    "Outdoor / patio speakers",
                    "Sonos / wireless multi-room audio",
                    "TV mounting + speaker bundle",
                    "Not sure yet",
                ],
            },
            {
                "name": "room_details",
                "label": "Room & wall/ceiling details (e.g. living room, patio, drywall vs. brick/stucco, ceiling height, or anything else helpful)",
                "type": "textarea",
                "required": False,
            },
            {
                "name": "hide_wires",
                "label": "Do you want speaker wires hidden inside the wall or ceiling?",
                "type": "radio",
                "required": False,
                "options": [
                    "Yes, hide wires in-wall/ceiling",
                    "No, surface/wireless is fine",
                    "Not sure",
                ],
            },
        ],
    },
}


def form_for(service):
    return FORMS.get(service) or FORMS["tv-mounting"]
