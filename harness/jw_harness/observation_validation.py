"""Validate measured browser observations, never equate DOM presence with success."""

import re

from .files import Json, Object, object_value


def child(value: Object, key: str) -> Object:
    candidate = value.get(key)
    return candidate if isinstance(candidate, dict) else {}


def number(value: Json) -> float:
    return (
        float(value)
        if isinstance(value, (int, float)) and not isinstance(value, bool)
        else float("nan")
    )


def require(valid: bool, reason: str) -> None:
    if not valid:
        raise ValueError(reason)


def font_size(styles: Object, selector: str) -> float:
    value = child(styles, selector).get("fontSize")
    match = re.match(r"[+-]?(?:\d+\.?\d*|\.\d+)", value) if isinstance(value, str) else None
    return float(match[0]) if match else float("nan")


def validate_document_appearance(data: Object) -> None:
    samples = data.get("themes", [])
    if not isinstance(samples, list):
        raise ValueError("Document themes missing")
    for theme in ("light", "dark"):
        sample = next(
            (
                object_value(item)
                for item in samples
                if isinstance(item, dict) and item.get("theme") == theme
            ),
            {},
        )
        styles = child(sample, "content")
        require(
            bool(styles) and styles == sample.get("editor"),
            f"Document {theme} editor/view presentation differs or is missing",
        )
        require(
            font_size(styles, "h2") > font_size(styles, "h3") > font_size(styles, "h4") > 16,
            f"Document {theme} headings not rendered",
        )
        expected = {
            "span.jw-color-blue": {
                "color": "rgb(29, 78, 216)",
                "backgroundColor": "rgb(254, 240, 138)",
            },
            "p.jw-text-lg": {"fontSize": "18px", "lineHeight": "36px"},
            "ul.jw-task-list": {"listStyleType": "none", "paddingInlineStart": "0px"},
            "td.jw-cell-middle": {"verticalAlign": "middle", "borderTopColor": "rgba(0, 0, 0, 0)"},
            "hr": {"borderTopWidth": "1px"},
        }
        require(
            all(
                child(styles, selector).get(key) == value
                for selector, values in expected.items()
                for key, value in values.items()
            ),
            f"Document {theme} explicit tokens not rendered",
        )


def validate_mobile_layout(data: Object) -> None:
    viewport = child(data, "viewport")
    values = [
        viewport.get("width"),
        viewport.get("height"),
        data.get("toolbarClientWidth"),
        data.get("toolbarScrollWidth"),
        data.get("bodyScrollWidth"),
    ]
    require(
        all(type(value) is int and value > 0 for value in values),
        "Mobile layout measurements missing",
    )
    require(
        number(viewport.get("width")) <= 480
        and number(viewport.get("height")) >= 600
        and data.get("theme") == "dark",
        "Mobile dark viewport outside supported range",
    )
    require(
        number(data.get("toolbarScrollWidth")) <= number(data.get("toolbarClientWidth")) + 1,
        "Mobile toolbar overflows horizontally",
    )
    require(
        number(data.get("bodyScrollWidth")) <= number(viewport.get("width")) + 1,
        "Mobile page overflows horizontally",
    )


def validate_functional_audit(data: Object) -> None:
    observations = child(data, "observations")
    multilingual = child(observations, "multilingual")
    require(
        multilingual.get("rapidSwitchSavedBoth") is True
        and number(multilingual.get("productId")) > 0,
        "Actual rapid multilingual save proof missing",
    )
    empty = child(observations, "emptyBody")
    require(
        empty.get("rejectedRequests") == 18 and empty.get("contentHashesPreserved") is True,
        "Actual empty-body HTTP rejection proof missing",
    )
    images = child(observations, "images")
    for surface in ("public", "admin"):
        image = child(images, surface)
        require(
            number(image.get("postId")) > 0
            and number(image.get("loadedWidth")) > 0
            and image.get("savedAndReopened") is True,
            f"Actual {surface} image upload/save/reopen proof missing",
        )
    require(
        images.get("invalidRejected") is True and images.get("retryRejected") is True,
        "Actual invalid image rejection/retry proof missing",
    )
    mp4 = child(observations, "mp4")
    name = mp4.get("filename")
    require(
        number(mp4.get("postId")) > 0
        and isinstance(name, str)
        and bool(re.search(r"\.mp4$", name, re.I))
        and mp4.get("controls") is True
        and number(mp4.get("duration")) > 0
        and number(mp4.get("timeAfter")) > number(mp4.get("timeBefore"))
        and mp4.get("rangeStatus") == 206,
        "Actual MP4 upload/playback/filename/Range proof missing",
    )
    urls = child(observations, "urls")
    expected: Object = {
        "typedYoutubeCount": 1,
        "savedAndReopened": True,
        "socialCardCount": 1,
        "failedOriginalLinkCount": 1,
        "failedCardCount": 0,
    }
    require(
        all(
            (urls.get(key) is value if isinstance(value, bool) else number(urls.get(key)) == value)
            for key, value in expected.items()
        ),
        "Actual automatic URL success/failure roundtrip proof missing",
    )
