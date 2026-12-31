"""Schema cases of modify_dashboard_item changing what an item shows."""

from schema_cases.schema_case import Case

from tableau_local_mcp.tools import dashboard_item_modify, dashboard_items

# The new item gets id 6, the next free id of BASE_TWB
_ITEM = "//dashboards/dashboard[@name='Dash']/zones//zone[@id='6']"
_BACKGROUND = "zone-style/format[@attr='background-color']"

_ADD_ITEM = (
    dashboard_items.add_dashboard_item,
    dashboard_items.AddDashboardItemInput,
)
_MODIFY = (
    dashboard_item_modify.modify_dashboard_item,
    dashboard_item_modify.ModifyDashboardItemInput,
)

CASES = [
    Case(
        "modify_dashboard_item-image_url",
        *_MODIFY,
        {"dashboard_name": "Dash", "item_id": "6", "url": "new.png"},
        xpath=f"{_ITEM}[@param='new.png'][@image-file-url='new.png']",
        setup=(
            (
                *_ADD_ITEM,
                {"dashboard_name": "Dash", "item_type": "image", "url": "logo.png"},
            ),
        ),
    ),
    Case(
        "modify_dashboard_item-set_background",
        *_MODIFY,
        {"dashboard_name": "Dash", "item_id": "6", "background_color": "#00FF00"},
        xpath=f"{_ITEM}/{_BACKGROUND}[@value='#00FF00']",
        setup=((*_ADD_ITEM, {"dashboard_name": "Dash", "item_type": "blank"}),),
    ),
    Case(
        "modify_dashboard_item-remove_background",
        *_MODIFY,
        {"dashboard_name": "Dash", "item_id": "6", "background_color": "none"},
        xpath=f"{_ITEM}[not({_BACKGROUND})]",
        setup=(
            (
                *_ADD_ITEM,
                {
                    "dashboard_name": "Dash",
                    "item_type": "blank",
                    "background_color": "#FF0000",
                },
            ),
        ),
    ),
]
