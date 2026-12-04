"""Application-wide constants."""

# --- Date / time formats ---------------------------------------------------------

DATE_FORMAT = "%Y-%m-%d"  # ISO date: CLI input parsing and DB range queries
EVENT_DATE_DISPLAY_FORMAT = "%d.%m.%Y"  # Russian display format stored in event properties
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"

# --- Shared defaults -------------------------------------------------------------

DEFAULT_USER_ID = 1
DEFAULT_FOLDER = (
    "/Users/evgeniikorobkov/Downloads/New Folder With Items"  # default for every folder argument
)

# --- Local image conversion -------------------------------------------------------

LOCAL_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".tiff", ".tif")
LOCAL_IMAGE_MAX_DIM = 780

# --- Pin iblock ------------------------------------------------------------------

PIN_IBLOCK_ID = 38
PIN_IBLOCK_SECTION_ID = None

PIN_DEFAULT_SORT = 50

PIN_LINK_PROPERTY_ID = 150
PIN_BUTTON_TEXT_PROPERTY_ID = 149
PIN_NAME_PROPERTY_ID = 148

# Slider on /events/ crops pictures to this ratio via Bitrix resize_cache; pins skip
# that step, so we crop to it ourselves when copying an event's picture to a pin.
PIN_IMAGE_WIDTH = 848
PIN_IMAGE_HEIGHT = 372

# --- Event iblock ----------------------------------------------------------------

EVENT_IBLOCK_ID = 6
EVENT_IBLOCK_SECTION_ID = 7
EVENT_IBLOCK_TYPE_ID = "recital"
EVENT_IBLOCK_CODE = "recital"
EVENT_IBLOCK_EXTERNAL_ID = "6"

EVENT_DEFAULT_SORT = 500

EVENT_TIME_PROPERTY_ID = 14
EVENT_DATE_PROPERTY_ID = 15
EVENT_PRICE_PROPERTY_ID = 129
EVENT_LINK_PROPERTY_ID = 103  # Property ID for ticket purchase link
EVENT_PURCHASE_LINK_PROPERTY_ID = 103  # Property ID for ticket purchase link
EVENT_REGISTRATION_LINK_PROPERTY_ID = 108  # Property ID for registration link
EVENT_DESCRIPTION_BUY_TICKET_PROPERTY_ID = 173  # Description for ticket purchase/registration
EVENT_PHONE_PROPERTY_ID = 134  # Phone number property
EVENT_EMAIL_PROPERTY_ID = 133  # Email property
EVENT_ADDRESS_PROPERTY_ID = 132  # Address property
EVENT_LOCATION_PROPERTY_ID = 131  # Location property
EVENT_TYPE_OF_ACTIVITY_PROPERTY_ID = 19  # Type of activity property

# Default values for new properties
DEFAULT_PHONE = "+7 495 695-75-47"
DEFAULT_EMAIL = "gogolinfo@yandex.ru"
DEFAULT_ADDRESS = "Никитский бульвар, д.\xa07А, м.\xa0Арбатская"
LECTURE_HALL_ADDRESS = "Никитский бульвар, д.\xa07, м.\xa0Арбатская"
DEFAULT_LOCATION_ID = 83  # Театральная гостиная

# Location enum IDs (b_iblock_property_enum, property_id = EVENT_LOCATION_PROPERTY_ID)
LOCATION_READING_ROOM_ID = 81  # Читальный зал
LOCATION_NEW_WING_ID = 82  # Новое крыло
LOCATION_THEATRE_LOUNGE_ID = 83  # Театральная гостиная
LOCATION_EXHIBITION_HALL_ID = 84  # Выставочный зал
LOCATION_MOSCOW_ID = 85  # Москва (outdoor/offsite)
LOCATION_MUSEUM_ID = 86  # Музей

MOSCOW_LOCATION_ID = LOCATION_MOSCOW_ID

# --- Chronograph iblock ----------------------------------------------------------

CHRONOGRAPH_IBLOCK_ID = 8

CHRONOGRAPH_DEFAULT_SORT = 500
CHRONOGRAPH_YEAR_PROPERTY_ID = 23
CHRONOGRAPH_YEAR_OFFSET = 5  # years between source and destination sections

# --- Exhibition iblock -----------------------------------------------------------

EXHIBITION_IBLOCK_ID = 14
EXHIBITION_DEFAULT_SORT = 500
EXHIBITION_URL_TEMPLATE = "https://www.domgogolya.ru/bibset/{id}/"
EXHIBITION_SECTION_PROPERTY_ID = 47
EXHIBITION_DATE_PROPERTY_ID = 211

# --- Book iblock -----------------------------------------------------------------

BOOK_IBLOCK_ID = 9
BOOK_DEFAULT_SORT = 500

BOOK_FULL_BIB_PROPERTY_ID = 30
BOOK_AUTHOR_PROPERTY_ID = 31
BOOK_CITY_PROPERTY_ID = 57
BOOK_PUBLISHER_PROPERTY_ID = 58
BOOK_YEAR_PROPERTY_ID = 59

# Existing sections for new-arrivals / Gogoliana flows
BOOK_SECTION_NEW_ARRIVALS_ID = 13  # Новые поступления
BOOK_SECTION_GOGOLIANA_ID = 146  # Гоголиана

# Image resizing for books
BOOK_MAX_IMAGE_DIM = 780

# --- Virtual exhibition iblock ---------------------------------------------------

VIRTUAL_EXHIBITION_IBLOCK_ID = 5
VIRTUAL_EXHIBITION_IBLOCK_SECTION_ID = 283
VIRTUAL_EXHIBITION_DEFAULT_SORT = 500
VIRTUAL_EXHIBITION_URL_TEMPLATE = "https://www.domgogolya.ru/exhibitions/{id}/"

# Properties on the exhibition element
VIRTUAL_EXHIBITION_PROP_TYPE_ID = 9  # iblock type (enum list)
VIRTUAL_EXHIBITION_PROP_TYPE_VALUE = 61  # value_enum for prop 9
VIRTUAL_EXHIBITION_PROP_ACTIVE_FROM_ID = 54
VIRTUAL_EXHIBITION_PROP_ACTIVE_TO_ID = 55
VIRTUAL_EXHIBITION_PROP_SORT_ID = 66
VIRTUAL_EXHIBITION_PROP_SUBTITLE_ID = 196  # short sub-header text

# Per-item property IDs (linked by scp_XXXX description key)
VIRTUAL_EXHIBITION_PROP_ITEM_NAME_ID = 197
VIRTUAL_EXHIBITION_PROP_ITEM_BIB_ID = 198
VIRTUAL_EXHIBITION_PROP_ITEM_DESC_ID = 199
VIRTUAL_EXHIBITION_PROP_ITEM_IMAGE_ID = 200
VIRTUAL_EXHIBITION_PROP_ITEM_LINK_ID = 205  # PHP-serialised linking array

# Category / section link property
VIRTUAL_EXHIBITION_PROP_CATEGORY_ID = 213
VIRTUAL_EXHIBITION_PROP_CATEGORY_VALUE = 120  # value_enum for prop 213

# Image resizing
VIRTUAL_EXHIBITION_MAX_IMAGE_DIM = 1280

# --- Art exhibition (shares iblock 5 with virtual exhibitions) -------------------

ART_EXHIBITION_SECTION_ID = 5  # Художественные выставки

ART_EXHIBITION_PROP_TYPE_ID = 9
ART_EXHIBITION_PROP_TYPE_VALUE = 5  # Художественная
ART_EXHIBITION_PROP_ACTIVE_FROM_ID = 54
ART_EXHIBITION_PROP_ACTIVE_TO_ID = 55
ART_EXHIBITION_PROP_SORT_ID = 66
ART_EXHIBITION_PROP_LOCATION_ID = 121
ART_EXHIBITION_PROP_LOCATION_VALUE = 78  # Выставочный зал
ART_EXHIBITION_PROP_TYPE_NEW_WING_VALUE = 46  # Новое крыло (prop 9)
ART_EXHIBITION_PROP_LOCATION_NEW_WING_VALUE = 76  # Новое крыло (prop 121)
ART_EXHIBITION_PROP_TICKET_URL_ID = 110  # "Купить билет"
ART_EXHIBITION_PROP_SHOW_ON_NEW_WING_ID = 213  # "Выводить на странице /new_wing"
ART_EXHIBITION_PROP_SHOW_ON_NEW_WING_VALUE = 119  # да
ART_EXHIBITION_GALLERY_PROPERTY_ID = 11  # "Галерея" (MORE_PHOTO), multiple file property

ART_EXHIBITION_MAX_IMAGE_DIM = 1280

# --- News iblock -----------------------------------------------------------------

NEWS_IBLOCK_ID = 1
NEWS_DEFAULT_SORT = 500

NEWS_GALLERY_PROPERTY_ID = 10  # "Галерея" (MORE_PHOTO), multiple file property

NEWS_MAX_IMAGE_DIM = 780

NEWS_TAG_DEFAULT = "Дом Гоголя"
NEWS_TAG_PARTNERS = "Партнеры"

# --- Calendar --------------------------------------------------------------------

DECEMBER = 12

MONTH_NAMES: dict[int, str] = {
    1: "Январь",
    2: "Февраль",
    3: "Март",
    4: "Апрель",
    5: "Май",
    6: "Июнь",
    7: "Июль",
    8: "Август",
    9: "Сентябрь",
    10: "Октябрь",
    11: "Ноябрь",
    12: "Декабрь",
}

EVENT_INLINE_IMAGE_WIDTH = 150
