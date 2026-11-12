"""Fail-closed Microsoft PowerPoint for Mac adapter.

The module deliberately keeps host automation narrow:

* ``doctor`` is static and never sends an AppleEvent.
* every host action executes one of the fixed AppleScript templates below;
  callers can provide data, never code.
* a source PPTX is never opened by PowerPoint.  Work happens on an exact-path
  copy inside PowerPoint's macOS container; an unpublished, non-overwriting
  work output is returned for the controller to publish.
* unknown or unsaved presentations in an already-running PowerPoint process
  block the operation by default.  The adapter never quits PowerPoint.

Complex creation and grouping operations are intentionally reported as
``requires_vba``.  The repository contains auditable VBA source, but this
module does not pretend that a compiled or installed PPAM exists.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import plistlib
import re
import signal
import shutil
import stat
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Mapping, Protocol, Sequence
import uuid
import xml.etree.ElementTree as ET
import zipfile

try:  # Package import in production; absolute fallback keeps direct audit tests usable.
    from ..io_utils import CoreError
    from ..security import preflight_pptx
except ImportError:  # pragma: no cover - exercised by standalone adapter audits
    from gorden_incremental.io_utils import CoreError
    from gorden_incremental.security import preflight_pptx


SCHEMA_VERSION = "powerpoint-adapter.v1"
SNAPSHOT_SCHEMA_VERSION = "native_snapshot.v1"
PATCH_SCHEMA_VERSION = "ppt_patch.v1"

DEFAULT_APP_PATH = Path("/Applications/Microsoft PowerPoint.app")
POWERPOINT_BUNDLE_ID = "com.microsoft.Powerpoint"
EXPECTED_TEAM_ID = "UBF8T346G9"
CONTAINER_RELATIVE = Path(
    "Library/Containers/com.microsoft.Powerpoint/Data/Documents/"
    "GordenPPTIncremental"
)
MAX_PATCH_BYTES = 512 * 1024
MAX_OPERATIONS = 200
MAX_TEXT_LENGTH = 100_000
MAX_OSASCRIPT_OUTPUT_BYTES = 1_048_576
DEFAULT_OSASCRIPT_TIMEOUT_SECONDS = 120.0
# PowerPoint 16.111 on macOS can acknowledge ``close ... saving no`` quickly
# while retaining the presentation reference and file handle for roughly a
# minute.  Keep the cleanup subprocess alive long enough to verify exact-path
# disappearance instead of misclassifying that host-side drain as a failure.
CLEANUP_OSASCRIPT_TIMEOUT_SECONDS = 105.0
PHASE0_STAGE_TIMEOUT_SECONDS = 105.0
CLEANUP_RELEASE_TIMEOUT_SECONDS = 120.0
CLEANUP_RELEASE_POLL_SECONDS = 2.0
POINT_TO_EMU = 12_700
PARSER_COMPILER_ID = "gorden_incremental.adapters.powerpoint:parser-compiler-v1"
BACKEND_ID = "powerpoint-mac-fixed-automation-v1"
_OPERATION_BINDING_FIELDS = (
    "backend_id",
    "host_version",
    "capability_fingerprint",
    "runtime_ready",
    "functional_capabilities_verified",
    "functional_evidence_sha256",
    "functional_evidence_schema_version",
    "functional_evidence_suite_id",
)

PHASE0_STAGES = (
    "open",
    "path",
    "slide",
    "page_setup",
    "shape",
    "text",
    "run",
    "fill",
    "line",
    "group",
    "close",
)
PHASE0_STAGE_SET = frozenset(PHASE0_STAGES)
PHASE0_PRIMARY_FIXTURE_NAME = "phase0-powerpoint-fixture.pptx"
PHASE0_GROUP_FIXTURE_NAME = "phase0-powerpoint-group-fixture.pptx"
PHASE0_PRIMARY_SHAPE_NAME = "Gorden_Phase0_TextCard"
PHASE0_GROUP_SHAPE_NAME = "Gorden_Phase0_Group"
PHASE0_GROUP_CHILD_NAMES = frozenset(
    {"Gorden_Phase0_GroupChild_A", "Gorden_Phase0_GroupChild_B"}
)
PHASE0_MAX_FIXTURE_BYTES = 5 * 1024 * 1024

REQUIRED_SDEF_PROPERTIES: Mapping[str, frozenset[str]] = {
    "presentation": frozenset({"full name", "saved", "page setup"}),
    "page setup": frozenset({"slide width"}),
    "slide": frozenset({"custom layout", "slide ID", "slide index"}),
    "custom layout": frozenset({"width", "height"}),
    "shape": frozenset(
        {
            "child",
            "fill format",
            "has text frame",
            "height",
            "left position",
            "line format",
            "media type",
            "name",
            "rotation",
            "shape type",
            "text frame",
            "top",
            "visible",
            "width",
            "z order position",
        }
    ),
    "text frame": frozenset({"has text", "text range"}),
    "text range": frozenset({"content", "font"}),
    "font": frozenset(
        {"bold", "font color", "font name", "font size", "italic"}
    ),
    "picture": frozenset(
        {"file name", "link to file", "picture format", "save with document"}
    ),
    "picture format": frozenset(
        {"crop bottom", "crop left", "crop right", "crop top"}
    ),
    "fill format": frozenset(
        {"fill format type", "fore color", "transparency", "visible"}
    ),
    "line format": frozenset({"fore color", "line weight", "transparency"}),
}
REQUIRED_SDEF_ELEMENTS: Mapping[str, frozenset[str]] = {
    "presentation": frozenset({"slide"}),
    "slide": frozenset({"shape"}),
    "shape": frozenset({"shape"}),
    "text range": frozenset({"character"}),
}

APPLE_SCRIPT_OPS = frozenset(
    {
        "set_text",
        "set_font",
        "set_fill_color",
        "set_position",
        "set_size",
        "set_rotation",
        "set_visibility",
        "set_picture_crop",
        "set_transparency",
        "set_z_order",
        "delete",
    }
)
VBA_REQUIRED_OPS = frozenset(
    {"add_textbox", "add_shape", "add_picture", "group", "ungroup"}
)
ALLOWED_OPS = APPLE_SCRIPT_OPS | VBA_REQUIRED_OPS
Z_ORDER_VALUES = frozenset(
    {"front", "back", "forward", "backward", "front_of_text", "behind_text"}
)
DELETE_TARGET_KIND_BY_SHAPE_TYPE = {
    1: "basic_shape",
    11: "picture",
    13: "picture",
    17: "text_box",
}
DELETABLE_TARGET_KINDS = frozenset(DELETE_TARGET_KIND_BY_SHAPE_TYPE.values())


INVENTORY_SCRIPT = r'''-- GORDEN_FIXED_TEMPLATE:inventory-v1
on replaceText(theText, searchString, replacementString)
    set AppleScript's text item delimiters to searchString
    set theItems to every text item of theText
    set AppleScript's text item delimiters to replacementString
    set theText to theItems as text
    set AppleScript's text item delimiters to ""
    return theText
end replaceText

on esc(theValue)
    set s to theValue as text
    set s to my replaceText(s, "\\", "\\\\")
    set s to my replaceText(s, tab, "\\t")
    set s to my replaceText(s, return, "\\r")
    set s to my replaceText(s, linefeed, "\\n")
    return s
end esc

tell application "Microsoft PowerPoint"
    set outputLines to {}
    repeat with presentationIndex from 1 to (count of presentations)
        set pFullName to ""
        set pSaved to false
        try
            set pFullName to full name of presentation presentationIndex as text
        end try
        try
            set pSaved to saved of presentation presentationIndex as boolean
        end try
        set end of outputLines to "DOC" & tab & my esc(pFullName) & tab & (pSaved as text)
    end repeat
    set AppleScript's text item delimiters to linefeed
    set outputText to outputLines as text
    set AppleScript's text item delimiters to ""
    return outputText
end tell
'''


SNAPSHOT_SCRIPT = r'''-- GORDEN_FIXED_TEMPLATE:snapshot-v1
on replaceText(theText, searchString, replacementString)
    set AppleScript's text item delimiters to searchString
    set theItems to every text item of theText
    set AppleScript's text item delimiters to replacementString
    set theText to theItems as text
    set AppleScript's text item delimiters to ""
    return theText
end replaceText

on esc(theValue)
    set s to theValue as text
    set s to my replaceText(s, "\\", "\\\\")
    set s to my replaceText(s, tab, "\\t")
    set s to my replaceText(s, return, "\\r")
    set s to my replaceText(s, linefeed, "\\n")
    return s
end esc

on safeValue(theValue)
    try
        return my esc(theValue)
    on error
        return "unsupported"
    end try
end safeValue

on rgbValue(theValue)
    try
        set channels to theValue as list
        if (count of channels) is not 3 then return "unsupported"
        return ((item 1 of channels as integer) as text) & "," & ((item 2 of channels as integer) as text) & "," & ((item 3 of channels as integer) as text)
    on error
        return "unsupported"
    end try
end rgbValue

on shapeTypeNumber(theValue)
    set shapeLabel to theValue as text
    if shapeLabel is "shape type unset" then return -2
    if shapeLabel is "shape type auto" then return 1
    if shapeLabel is "shape type callout" then return 2
    if shapeLabel is "shape type chart" then return 3
    if shapeLabel is "shape type comment" then return 4
    if shapeLabel is "shape type free form" then return 5
    if shapeLabel is "shape type group" then return 6
    if shapeLabel is "shape type embedded OLE control" then return 7
    if shapeLabel is "shape type form control" then return 8
    if shapeLabel is "shape type line" then return 9
    if shapeLabel is "shape type linked OLE object" then return 10
    if shapeLabel is "shape type linked picture" then return 11
    if shapeLabel is "shape type OLE control" then return 12
    if shapeLabel is "shape type picture" then return 13
    if shapeLabel is "shape type place holder" then return 14
    if shapeLabel is "shape type word art" then return 15
    if shapeLabel is "shape type media" then return 16
    if shapeLabel is "shape type text box" then return 17
    if shapeLabel is "shape type script anchor" then return 18
    if shapeLabel is "shape type table" then return 19
    if shapeLabel is "shape type canvas" then return 20
    if shapeLabel is "shape type diagram" then return 21
    if shapeLabel is "shape type ink" then return 22
    if shapeLabel is "shape type ink comment" then return 23
    if shapeLabel is "shape type smartart graphic" then return 24
    if shapeLabel is "shape type slicer" then return 25
    if shapeLabel is "shape type web video" then return 26
    if shapeLabel is "shape type content application" then return 27
    if shapeLabel is "shape type graphic" then return 28
    if shapeLabel is "shape type linked graphic" then return 29
    if shapeLabel is "shape type 3d model" then return 30
    if shapeLabel is "shape type linked 3d model" then return 31
    return "unsupported"
end shapeTypeNumber

on findExactPresentationIndex(expectedPath)
    tell application "Microsoft PowerPoint"
        set hitIndexes to {}
        repeat with presentationIndex from 1 to (count of presentations)
            try
                if (full name of presentation presentationIndex as text) is expectedPath then set end of hitIndexes to presentationIndex
            end try
        end repeat
        if (count of hitIndexes) is not 1 then error "exact_path_resolution_failed" number 17001
        return item 1 of hitIndexes as integer
    end tell
end findExactPresentationIndex

on exactShapeIndex(targetPresentationIndex, slideIndexValue, expectedName)
    tell application "Microsoft PowerPoint"
        set targetSlide to slide slideIndexValue of presentation targetPresentationIndex
        set hitIndexes to {}
        repeat with shapeIndexValue from 1 to (count of shapes of targetSlide)
            considering case
                if (name of shape shapeIndexValue of targetSlide as text) is expectedName then set end of hitIndexes to shapeIndexValue
            end considering
        end repeat
        if (count of hitIndexes) is not 1 then error "ambiguous_or_missing_shape" number 17003
        return item 1 of hitIndexes as integer
    end tell
end exactShapeIndex

on uniqueTopLevelShapeNames(targetPresentationIndex, slideIndexValue)
    tell application "Microsoft PowerPoint"
        set targetSlide to slide slideIndexValue of presentation targetPresentationIndex
        set shapeNames to {}
        repeat with shapeIndexValue from 1 to (count of shapes of targetSlide)
            set shapeNameValue to name of shape shapeIndexValue of targetSlide as text
            if shapeNameValue is "" then error "shape_name_missing" number 17071
            if shapeNameValue is in shapeNames then error "duplicate_shape_name" number 17072
            set end of shapeNames to shapeNameValue
        end repeat
        return shapeNames
    end tell
end uniqueTopLevelShapeNames

on run argv
    if (count of argv) is not 1 then error "invalid_argument_count" number 17000
    set expectedPath to item 1 of argv
    set targetPresentation to missing value
    tell application "Microsoft PowerPoint"
        open POSIX file expectedPath
        set targetPresentationIndex to my findExactPresentationIndex(expectedPath)
        set targetPresentation to presentation targetPresentationIndex
        try
            set outputLines to {}
            set slideWidthValue to "unsupported"
            set slideHeightValue to "unsupported"
            try
                set slideWidthValue to slide width of page setup of targetPresentation
            end try
            try
                if (count of slides of targetPresentation) > 0 then
                    set slideHeightValue to height of custom layout of slide 1 of targetPresentation
                end if
            end try
            set end of outputLines to "PRESENTATION" & tab & my esc(expectedPath) & tab & (count of slides of targetPresentation as text) & tab & my safeValue(slideWidthValue) & tab & my safeValue(slideHeightValue)

            repeat with slidePositionValue from 1 to (count of slides of targetPresentation)
                set slideIndexValue to slidePositionValue as integer
                set s to slide slideIndexValue of targetPresentation
                set slideIdValue to "unsupported"
                set slideNameValue to "unsupported"
                try
                    set slideIdValue to slide ID of s
                end try
                try
                    set slideNameValue to name of s
                end try
                set end of outputLines to "SLIDE" & tab & my safeValue(slideIndexValue) & tab & my safeValue(slideIdValue) & tab & my safeValue(slideNameValue)

                set frozenShapeNames to my uniqueTopLevelShapeNames(targetPresentationIndex, slideIndexValue)
                set shapeIndexValue to 0
                repeat with frozenShapeNameReference in frozenShapeNames
                    set shapeIndexValue to shapeIndexValue + 1
                    set frozenShapeName to frozenShapeNameReference as text
                    set liveShapeIndexValue to my exactShapeIndex(targetPresentationIndex, slideIndexValue, frozenShapeName)
                    set shp to shape liveShapeIndexValue of s
                    set shapeTypeValue to my shapeTypeNumber(shape type of shp)
                    set textValue to "not_applicable"
                    set fontNameValue to "not_applicable"
                    set fontSizeValue to "not_applicable"
                    set fontBoldValue to "not_applicable"
                    set fontItalicValue to "not_applicable"
                    set textRunsStatusValue to "not_applicable"
                    set textRunLines to {}
                    try
                        if has text frame of shp then
                            set tf to text frame of shp
                            set tr to text range of tf
                            set textValue to content of tr
                            set f to font of tr
                            set fontNameValue to font name of f
                            set fontSizeValue to font size of f
                            set fontBoldValue to bold of f
                            set fontItalicValue to italic of f
                            set uniformFontColorValue to my rgbValue(font color of f)
                            set textRunsStatusValue to "passed"
                            set textRunIndexValue to 0
                            set currentRunStyleKey to missing value
                            set currentRunTextValue to ""
                            set currentRunFontNameValue to ""
                            set currentRunFontSizeValue to ""
                            set currentRunBoldValue to ""
                            set currentRunItalicValue to ""
                            set currentRunColorValue to ""
                            repeat with characterRange in characters of tr
                                set characterFont to font of characterRange
                                set characterColor to my rgbValue(font color of characterFont)
                                set characterTextValue to content of characterRange as text
                                set characterFontNameValue to font name of characterFont
                                set characterFontSizeValue to font size of characterFont
                                set characterBoldValue to bold of characterFont
                                set characterItalicValue to italic of characterFont
                                set characterStyleKey to my safeValue(characterFontNameValue) & tab & my safeValue(characterFontSizeValue) & tab & my safeValue(characterBoldValue) & tab & my safeValue(characterItalicValue) & tab & my safeValue(characterColor)
                                if currentRunStyleKey is missing value then
                                    set currentRunStyleKey to characterStyleKey
                                    set currentRunTextValue to characterTextValue
                                    set currentRunFontNameValue to characterFontNameValue
                                    set currentRunFontSizeValue to characterFontSizeValue
                                    set currentRunBoldValue to characterBoldValue
                                    set currentRunItalicValue to characterItalicValue
                                    set currentRunColorValue to characterColor
                                else if characterStyleKey is currentRunStyleKey then
                                    set currentRunTextValue to currentRunTextValue & characterTextValue
                                else
                                    set textRunIndexValue to textRunIndexValue + 1
                                    set end of textRunLines to "TEXT_RUN" & tab & my safeValue(slideIndexValue) & tab & my safeValue(shapeIndexValue) & tab & my safeValue(textRunIndexValue) & tab & my safeValue(currentRunTextValue) & tab & my safeValue(currentRunFontNameValue) & tab & my safeValue(currentRunFontSizeValue) & tab & my safeValue(currentRunBoldValue) & tab & my safeValue(currentRunItalicValue) & tab & my safeValue(currentRunColorValue)
                                    set currentRunStyleKey to characterStyleKey
                                    set currentRunTextValue to characterTextValue
                                    set currentRunFontNameValue to characterFontNameValue
                                    set currentRunFontSizeValue to characterFontSizeValue
                                    set currentRunBoldValue to characterBoldValue
                                    set currentRunItalicValue to characterItalicValue
                                    set currentRunColorValue to characterColor
                                end if
                            end repeat
                            if currentRunStyleKey is not missing value then
                                set textRunIndexValue to textRunIndexValue + 1
                                set end of textRunLines to "TEXT_RUN" & tab & my safeValue(slideIndexValue) & tab & my safeValue(shapeIndexValue) & tab & my safeValue(textRunIndexValue) & tab & my safeValue(currentRunTextValue) & tab & my safeValue(currentRunFontNameValue) & tab & my safeValue(currentRunFontSizeValue) & tab & my safeValue(currentRunBoldValue) & tab & my safeValue(currentRunItalicValue) & tab & my safeValue(currentRunColorValue)
                            else if (textValue as text) is not "" then
                                set textRunIndexValue to 1
                                set end of textRunLines to "TEXT_RUN" & tab & my safeValue(slideIndexValue) & tab & my safeValue(shapeIndexValue) & tab & "1" & tab & my safeValue(textValue) & tab & my safeValue(fontNameValue) & tab & my safeValue(fontSizeValue) & tab & my safeValue(fontBoldValue) & tab & my safeValue(fontItalicValue) & tab & my safeValue(uniformFontColorValue)
                            end if
                        end if
                    on error
                        set textValue to "unsupported"
                        set fontNameValue to "unsupported"
                        set fontSizeValue to "unsupported"
                        set fontBoldValue to "unsupported"
                        set fontItalicValue to "unsupported"
                        set textRunsStatusValue to "unsupported"
                        set textRunLines to {}
                    end try

                    set cropLeftValue to "not_applicable"
                    set cropTopValue to "not_applicable"
                    set cropRightValue to "not_applicable"
                    set cropBottomValue to "not_applicable"
                    if shapeTypeValue is 11 or shapeTypeValue is 13 then
                        set cropLeftValue to "unsupported"
                        set cropTopValue to "unsupported"
                        set cropRightValue to "unsupported"
                        set cropBottomValue to "unsupported"
                        set duplicatePicture to missing value
                        try
                            set duplicatePicture to duplicate shp
                            scale height duplicatePicture factor 1.0 relative to original size true scale scale from top left
                            set originalHeightValue to height of duplicatePicture as real
                            set duplicatePictureFormat to picture format of duplicatePicture
                            set cropTopPoints to crop top of duplicatePictureFormat as real
                            set cropBottomPoints to crop bottom of duplicatePictureFormat as real
                            scale width duplicatePicture factor 1.0 relative to original size true scale scale from top left
                            set originalWidthValue to width of duplicatePicture as real
                            set duplicatePictureFormat to picture format of duplicatePicture
                            set cropLeftPoints to crop left of duplicatePictureFormat as real
                            set cropRightPoints to crop right of duplicatePictureFormat as real
                            set fullOriginalWidthValue to originalWidthValue + cropLeftPoints + cropRightPoints
                            set fullOriginalHeightValue to originalHeightValue + cropTopPoints + cropBottomPoints
                            if fullOriginalWidthValue <= 0 or fullOriginalHeightValue <= 0 then error "invalid_original_picture_size" number 17060
                            set cropLeftValue to cropLeftPoints / fullOriginalWidthValue
                            set cropTopValue to cropTopPoints / fullOriginalHeightValue
                            set cropRightValue to cropRightPoints / fullOriginalWidthValue
                            set cropBottomValue to cropBottomPoints / fullOriginalHeightValue
                            if cropLeftValue < 0 or cropLeftValue > 1 then error "invalid_crop_fraction" number 17061
                            if cropTopValue < 0 or cropTopValue > 1 then error "invalid_crop_fraction" number 17061
                            if cropRightValue < 0 or cropRightValue > 1 then error "invalid_crop_fraction" number 17061
                            if cropBottomValue < 0 or cropBottomValue > 1 then error "invalid_crop_fraction" number 17061
                        on error
                            set cropLeftValue to "unsupported"
                            set cropTopValue to "unsupported"
                            set cropRightValue to "unsupported"
                            set cropBottomValue to "unsupported"
                        end try
                        if duplicatePicture is not missing value then
                            try
                                delete duplicatePicture
                            end try
                        end if
                    end if

                    set fillVisibleValue to "unsupported"
                    set fillTypeValue to "unsupported"
                    set fillColorValue to "unsupported"
                    set fillTransparencyValue to "unsupported"
                    try
                        set shapeFill to fill format of shp
                        set fillVisibleValue to visible of shapeFill
                        set fillTypeValue to fill format type of shapeFill
                        set fillColorValue to my rgbValue(fore color of shapeFill)
                        set fillTransparencyValue to transparency of shapeFill
                    end try

                    set lineColorValue to "unsupported"
                    set lineTransparencyValue to "unsupported"
                    set lineWeightValue to "unsupported"
                    try
                        set shapeLine to line format of shp
                        set lineColorValue to my rgbValue(fore color of shapeLine)
                        set lineTransparencyValue to transparency of shapeLine
                        set lineWeightValue to line weight of shapeLine
                    end try

                    set mediaTypeValue to "unsupported"
                    set mediaFileNameValue to "unsupported"
                    set mediaLinkedValue to "unsupported"
                    set mediaEmbeddedValue to "unsupported"
                    try
                        set mediaTypeValue to media type of shp
                    end try
                    try
                        set mediaFileNameValue to file name of shp
                        set mediaLinkedValue to link to file of shp
                        set mediaEmbeddedValue to save with document of shp
                    end try

                    set childValue to "unsupported"
                    set groupChildrenCountValue to "unsupported"
                    try
                        set childValue to child of shp
                    end try
                    try
                        set groupChildrenCountValue to count of shapes of shp
                    end try

                    set end of outputLines to "SHAPE" & tab & my safeValue(slideIndexValue) & tab & my safeValue(shapeIndexValue) & tab & my safeValue(name of shp) & tab & my safeValue(shapeTypeValue) & tab & my safeValue(left position of shp) & tab & my safeValue(top of shp) & tab & my safeValue(width of shp) & tab & my safeValue(height of shp) & tab & my safeValue(rotation of shp) & tab & my safeValue(visible of shp) & tab & my safeValue(z order position of shp) & tab & my safeValue(textValue) & tab & my safeValue(fontNameValue) & tab & my safeValue(fontSizeValue) & tab & my safeValue(fontBoldValue) & tab & my safeValue(fontItalicValue) & tab & my safeValue(cropLeftValue) & tab & my safeValue(cropTopValue) & tab & my safeValue(cropRightValue) & tab & my safeValue(cropBottomValue) & tab & my safeValue(fillVisibleValue) & tab & my safeValue(fillTypeValue) & tab & my safeValue(fillColorValue) & tab & my safeValue(fillTransparencyValue) & tab & my safeValue(lineColorValue) & tab & my safeValue(lineTransparencyValue) & tab & my safeValue(lineWeightValue) & tab & my safeValue(textRunsStatusValue) & tab & my safeValue(mediaTypeValue) & tab & my safeValue(mediaFileNameValue) & tab & my safeValue(mediaLinkedValue) & tab & my safeValue(mediaEmbeddedValue) & tab & my safeValue(childValue) & tab & my safeValue(groupChildrenCountValue)
                    repeat with textRunLine in textRunLines
                        set end of outputLines to textRunLine as text
                    end repeat
                end repeat
            end repeat
            set AppleScript's text item delimiters to linefeed
            set outputText to outputLines as text
            set AppleScript's text item delimiters to ""
            return outputText
        on error errText number errNumber
            error errText number errNumber
        end try
    end tell
end run
'''


GROUP_FLATTEN_FOR_SNAPSHOT_SCRIPT = r'''-- GORDEN_FIXED_TEMPLATE:group-flatten-for-snapshot-v1
on replaceText(theText, searchString, replacementString)
    set AppleScript's text item delimiters to searchString
    set theItems to every text item of theText
    set AppleScript's text item delimiters to replacementString
    set theText to theItems as text
    set AppleScript's text item delimiters to ""
    return theText
end replaceText

on esc(theValue)
    set s to theValue as text
    set s to my replaceText(s, "\\", "\\\\")
    set s to my replaceText(s, tab, "\\t")
    set s to my replaceText(s, return, "\\r")
    set s to my replaceText(s, linefeed, "\\n")
    return s
end esc

on findExactPresentationIndex(expectedPath)
    tell application "Microsoft PowerPoint"
        set hitIndexes to {}
        repeat with presentationIndex from 1 to (count of presentations)
            try
                considering case
                    if (full name of presentation presentationIndex as text) is expectedPath then set end of hitIndexes to presentationIndex
                end considering
            end try
        end repeat
        if (count of hitIndexes) is not 1 then error "exact_path_resolution_failed" number 17001
        return item 1 of hitIndexes as integer
    end tell
end findExactPresentationIndex

on exactShapeIndex(targetPresentationIndex, slideIndexValue, expectedName)
    tell application "Microsoft PowerPoint"
        set targetSlide to slide slideIndexValue of presentation targetPresentationIndex
        set hitIndexes to {}
        repeat with shapeIndexValue from 1 to (count of shapes of targetSlide)
            considering case
                if (name of shape shapeIndexValue of targetSlide as text) is expectedName then set end of hitIndexes to shapeIndexValue
            end considering
        end repeat
        if (count of hitIndexes) is not 1 then error "ambiguous_or_missing_shape" number 17003
        return item 1 of hitIndexes as integer
    end tell
end exactShapeIndex

on uniqueTopLevelShapeNames(targetPresentationIndex, slideIndexValue)
    tell application "Microsoft PowerPoint"
        set targetSlide to slide slideIndexValue of presentation targetPresentationIndex
        set shapeNames to {}
        repeat with shapeIndexValue from 1 to (count of shapes of targetSlide)
            set shapeNameValue to name of shape shapeIndexValue of targetSlide as text
            if shapeNameValue is "" then error "shape_name_missing" number 17071
            if shapeNameValue is in shapeNames then error "duplicate_shape_name" number 17072
            set end of shapeNames to shapeNameValue
        end repeat
        return shapeNames
    end tell
end uniqueTopLevelShapeNames

on run argv
    if (count of argv) is not 1 then error "invalid_argument_count" number 17000
    set expectedPath to item 1 of argv as text
    tell application "Microsoft PowerPoint"
        open POSIX file expectedPath
        set targetPresentationIndex to my findExactPresentationIndex(expectedPath)
        set targetPresentation to presentation targetPresentationIndex
        set outputLines to {}
        repeat with slideIndexValue from 1 to (count of slides of targetPresentation)
            set targetSlide to slide slideIndexValue of targetPresentation
            set groupNames to {}
            repeat with shapeIndexValue from 1 to (count of shapes of targetSlide)
                if (shape type of shape shapeIndexValue of targetSlide as text) is "shape type group" then
                    set parentNameValue to name of shape shapeIndexValue of targetSlide as text
                    if parentNameValue is "" then error "group_name_missing" number 17071
                    if parentNameValue is in groupNames then error "duplicate_group_name" number 17072
                    set end of groupNames to parentNameValue
                end if
            end repeat
            repeat with parentNameReference in groupNames
                set parentNameValue to parentNameReference as text
                set beforeNames to my uniqueTopLevelShapeNames(targetPresentationIndex, slideIndexValue)
                set beforeCount to count of beforeNames
                set groupIndexValue to my exactShapeIndex(targetPresentationIndex, slideIndexValue, parentNameValue)
                set targetGroup to shape groupIndexValue of targetSlide
                if (shape type of targetGroup as text) is not "shape type group" then error "group_type_changed" number 17070
                set ungroupedRange to ungroup targetGroup
                set afterNames to my uniqueTopLevelShapeNames(targetPresentationIndex, slideIndexValue)
                set afterCount to count of afterNames
                if parentNameValue is in afterNames then error "group_name_reused_by_child" number 17074
                set childNames to {}
                repeat with afterNameReference in afterNames
                    set childNameValue to afterNameReference as text
                    if childNameValue is not in beforeNames then
                        set childIndexValue to my exactShapeIndex(targetPresentationIndex, slideIndexValue, childNameValue)
                        if (shape type of shape childIndexValue of targetSlide as text) is "shape type group" then error "nested_group_unsupported" number 17070
                        set end of childNames to childNameValue
                    end if
                end repeat
                if (count of childNames) < 1 then error "empty_group_unsupported" number 17073
                if (count of childNames) is not (afterCount - beforeCount + 1) then error "group_child_diff_ambiguous" number 17075
                set linkLine to "GROUP_LINK" & tab & (slideIndexValue as text) & tab & my esc(parentNameValue) & tab & ((count of childNames) as text)
                repeat with childNameValue in childNames
                    set linkLine to linkLine & tab & my esc(childNameValue)
                end repeat
                set end of outputLines to linkLine
            end repeat
        end repeat
        set AppleScript's text item delimiters to linefeed
        set outputText to outputLines as text
        set AppleScript's text item delimiters to ""
        return outputText
    end tell
end run
'''


APPLY_OPERATION_SCRIPT = r'''-- GORDEN_FIXED_TEMPLATE:apply-existing-shape-op-v1
on findExactPresentationIndex(expectedPath)
    tell application "Microsoft PowerPoint"
        set hitIndexes to {}
        repeat with presentationIndex from 1 to (count of presentations)
            try
                if (full name of presentation presentationIndex as text) is expectedPath then set end of hitIndexes to presentationIndex
            end try
        end repeat
        if (count of hitIndexes) is not 1 then error "exact_path_resolution_failed" number 17001
        return item 1 of hitIndexes as integer
    end tell
end findExactPresentationIndex

on boolValue(rawValue)
    if rawValue is "true" then return true
    if rawValue is "false" then return false
    error "invalid_boolean" number 17004
end boolValue

on run argv
    if (count of argv) < 4 then error "invalid_argument_count" number 17000
    set expectedPath to item 1 of argv
    set slideNumber to (item 2 of argv) as integer
    set expectedShapeName to item 3 of argv
    set operationName to item 4 of argv
    set targetPresentation to missing value

    tell application "Microsoft PowerPoint"
        open POSIX file expectedPath
        set targetPresentationIndex to my findExactPresentationIndex(expectedPath)
        set targetPresentation to presentation targetPresentationIndex
        try
            if slideNumber < 1 or slideNumber > (count of slides of targetPresentation) then error "slide_out_of_range" number 17002
            set targetSlide to slide slideNumber of targetPresentation
            set shapeHits to {}
            repeat with shp in shapes of targetSlide
                if (name of shp as text) is expectedShapeName then set end of shapeHits to shp
            end repeat
            if (count of shapeHits) is not 1 then error "ambiguous_or_missing_shape" number 17003
            set targetShape to item 1 of shapeHits

            if operationName is "set_text" then
                if (count of argv) is not 5 then error "invalid_set_text_arguments" number 17010
                set content of text range of text frame of targetShape to item 5 of argv
            else if operationName is "set_geometry" then
                if (count of argv) is not 9 then error "invalid_set_geometry_arguments" number 17011
                if item 5 of argv is not "__KEEP__" then set left position of targetShape to (item 5 of argv as real)
                if item 6 of argv is not "__KEEP__" then set top of targetShape to (item 6 of argv as real)
                if item 7 of argv is not "__KEEP__" then set width of targetShape to (item 7 of argv as real)
                if item 8 of argv is not "__KEEP__" then set height of targetShape to (item 8 of argv as real)
                if item 9 of argv is not "__KEEP__" then set rotation of targetShape to (item 9 of argv as real)
            else if operationName is "set_font" then
                if (count of argv) is not 11 then error "invalid_set_font_arguments" number 17012
                set targetFont to font of text range of text frame of targetShape
                if item 5 of argv is not "__KEEP__" then set font name of targetFont to item 5 of argv
                if item 6 of argv is not "__KEEP__" then set font size of targetFont to (item 6 of argv as real)
                if item 7 of argv is not "__KEEP__" then set bold of targetFont to my boolValue(item 7 of argv)
                if item 8 of argv is not "__KEEP__" then set italic of targetFont to my boolValue(item 8 of argv)
                if item 9 of argv is not "__KEEP__" then set font color of targetFont to {(item 9 of argv as integer), (item 10 of argv as integer), (item 11 of argv as integer)}
            else if operationName is "set_fill_color" then
                if (count of argv) is not 8 then error "invalid_set_fill_color_arguments" number 17020
                set colorTarget to item 5 of argv
                set colorValue to {(item 6 of argv as integer), (item 7 of argv as integer), (item 8 of argv as integer)}
                if colorTarget is "fill" then
                    set fore color of fill format of targetShape to colorValue
                else if colorTarget is "line" then
                    set fore color of line format of targetShape to colorValue
                else if colorTarget is "text" then
                    set font color of font of text range of text frame of targetShape to colorValue
                else
                    error "invalid_color_target" number 17021
                end if
            else if operationName is "set_visibility" then
                if (count of argv) is not 5 then error "invalid_set_visibility_arguments" number 17013
                set visible of targetShape to my boolValue(item 5 of argv)
            else if operationName is "set_crop" then
                if (count of argv) is not 8 then error "invalid_set_crop_arguments" number 17014
                set targetPictureFormat to picture format of targetShape
                if item 5 of argv is not "__KEEP__" then set crop left of targetPictureFormat to (item 5 of argv as real)
                if item 6 of argv is not "__KEEP__" then set crop top of targetPictureFormat to (item 6 of argv as real)
                if item 7 of argv is not "__KEEP__" then set crop right of targetPictureFormat to (item 7 of argv as real)
                if item 8 of argv is not "__KEEP__" then set crop bottom of targetPictureFormat to (item 8 of argv as real)
            else if operationName is "set_transparency" then
                if (count of argv) is not 5 then error "invalid_set_transparency_arguments" number 17015
                set transparency of fill format of targetShape to (item 5 of argv as real)
            else if operationName is "set_z_order" then
                if (count of argv) is not 5 then error "invalid_set_z_order_arguments" number 17016
                set zCommand to item 5 of argv
                if zCommand is "front" then
                    z order targetShape z order position bring shape to front
                else if zCommand is "back" then
                    z order targetShape z order position send shape to back
                else if zCommand is "forward" then
                    z order targetShape z order position bring shape forward
                else if zCommand is "backward" then
                    z order targetShape z order position send shape backward
                else if zCommand is "front_of_text" then
                    z order targetShape z order position bring shape in front of text
                else if zCommand is "behind_text" then
                    z order targetShape z order position send shape behind text
                else
                    error "invalid_z_order" number 17017
                end if
            else if operationName is "delete_shape" then
                if (count of argv) is not 4 then error "invalid_delete_arguments" number 17018
                delete targetShape
            else
                error "operation_not_allowlisted" number 17019
            end if

            save targetPresentation
            close targetPresentation saving yes
            return "OK"
        on error errText number errNumber
            try
                close targetPresentation saving no
            end try
            error errText number errNumber
        end try
    end tell
end run
'''


RENDER_PDF_SCRIPT = r'''-- GORDEN_FIXED_TEMPLATE:render-pdf-v1
on findExactPresentationIndex(expectedPath)
    tell application "Microsoft PowerPoint"
        set hitIndexes to {}
        repeat with presentationIndex from 1 to (count of presentations)
            try
                if (full name of presentation presentationIndex as text) is expectedPath then set end of hitIndexes to presentationIndex
            end try
        end repeat
        if (count of hitIndexes) is not 1 then error "exact_path_resolution_failed" number 17001
        return item 1 of hitIndexes as integer
    end tell
end findExactPresentationIndex

on run argv
    if (count of argv) is not 2 then error "invalid_argument_count" number 17000
    set expectedPath to item 1 of argv
    set outputPath to item 2 of argv
    set targetPresentation to missing value
    tell application "Microsoft PowerPoint"
        open POSIX file expectedPath
        set targetPresentationIndex to my findExactPresentationIndex(expectedPath)
        set targetPresentation to presentation targetPresentationIndex
        try
            save targetPresentation in POSIX file outputPath as save as PDF
            close targetPresentation saving no
            return "OK"
        on error errText number errNumber
            try
                close targetPresentation saving no
            end try
            error errText number errNumber
        end try
    end tell
end run
'''


CLEANUP_STAGED_PRESENTATION_SCRIPT = r'''-- GORDEN_FIXED_TEMPLATE:cleanup-staged-presentation-v1
on isLowerHex(theValue)
    if (length of theValue) is not 32 then return false
    set allowedCharacters to "0123456789abcdef"
    repeat with characterIndex from 1 to 32
        considering case
            if character characterIndex of theValue is not in allowedCharacters then return false
        end considering
    end repeat
    return true
end isLowerHex

on run argv
    if (count of argv) is not 1 then error "invalid_argument_count" number 17000
    set expectedPath to item 1 of argv as text
    set containerPrefix to (POSIX path of (path to home folder)) & "Library/Containers/com.microsoft.Powerpoint/Data/Documents/GordenPPTIncremental/session-"
    considering case
        if expectedPath does not start with containerPrefix then error "cleanup_path_outside_private_session" number 17030
    end considering

    set sessionAndFile to text ((length of containerPrefix) + 1) thru -1 of expectedPath
    set slashOffset to offset of "/" in sessionAndFile
    if slashOffset is not 33 then error "invalid_cleanup_session_path" number 17031
    set sessionIdentifier to text 1 thru 32 of sessionAndFile
    if not my isLowerHex(sessionIdentifier) then error "invalid_cleanup_session_path" number 17031
    set expectedFileName to text 34 thru -1 of sessionAndFile
    if expectedFileName is "" or expectedFileName contains "/" then error "invalid_cleanup_file_name" number 17032
    ignoring case
        if expectedFileName does not end with ".pptx" then error "invalid_cleanup_file_name" number 17032
    end ignoring

    tell application "Microsoft PowerPoint"
        set hitIndexes to {}
        repeat with presentationIndex from 1 to (count of presentations)
            try
                considering case
                    if (full name of presentation presentationIndex as text) is expectedPath then set end of hitIndexes to presentationIndex
                end considering
            end try
        end repeat
        if (count of hitIndexes) is 0 then return "NOT_OPEN"
        if (count of hitIndexes) is not 1 then error "cleanup_exact_path_not_unique" number 17033
        set targetPresentationIndex to item 1 of hitIndexes as integer
        set targetPresentation to presentation targetPresentationIndex
        close targetPresentation saving no
    end tell
    -- A single osascript process can retain a stale presentation collection
    -- after PowerPoint accepts CocoaStandard/coreclos.  Return after the exact
    -- close request; Python verifies disappearance with a fresh invocation.
    return "CLOSE_REQUESTED"
end run
'''


VERIFY_STAGED_PRESENTATION_CLOSED_SCRIPT = r'''-- GORDEN_FIXED_TEMPLATE:verify-staged-presentation-closed-v1
on run argv
    if (count of argv) is not 1 then error "invalid_argument_count" number 17000
    set expectedPath to item 1 of argv as text
    tell application "Microsoft PowerPoint"
        set remainingCount to 0
        repeat with presentationIndex from 1 to (count of presentations)
            try
                considering case
                    if (full name of presentation presentationIndex as text) is expectedPath then set remainingCount to remainingCount + 1
                end considering
            end try
        end repeat
    end tell
    if remainingCount is 0 then return "NOT_OPEN"
    if remainingCount is 1 then return "STILL_OPEN"
    error "cleanup_exact_path_not_unique" number 17033
end run
'''


PHASE0_PROBE_SCRIPT = r'''-- GORDEN_FIXED_TEMPLATE:powerpoint-phase0-one-stage-v1
on isAllowedStage(stageName)
    return stageName is in {"open", "path", "slide", "page_setup", "shape", "text", "run", "fill", "line", "group", "close"}
end isAllowedStage

on rgbText(theValue)
    set channels to theValue as list
    if (count of channels) is not 3 then error "invalid_rgb" number 17046
    return ((item 1 of channels as integer) as text) & "," & ((item 2 of channels as integer) as text) & "," & ((item 3 of channels as integer) as text)
end rgbText

on shapeTypeNumber(theValue)
    set shapeLabel to theValue as text
    if shapeLabel is "shape type unset" then return -2
    if shapeLabel is "shape type auto" then return 1
    if shapeLabel is "shape type callout" then return 2
    if shapeLabel is "shape type chart" then return 3
    if shapeLabel is "shape type comment" then return 4
    if shapeLabel is "shape type free form" then return 5
    if shapeLabel is "shape type group" then return 6
    if shapeLabel is "shape type embedded OLE control" then return 7
    if shapeLabel is "shape type form control" then return 8
    if shapeLabel is "shape type line" then return 9
    if shapeLabel is "shape type linked OLE object" then return 10
    if shapeLabel is "shape type linked picture" then return 11
    if shapeLabel is "shape type OLE control" then return 12
    if shapeLabel is "shape type picture" then return 13
    if shapeLabel is "shape type place holder" then return 14
    if shapeLabel is "shape type word art" then return 15
    if shapeLabel is "shape type media" then return 16
    if shapeLabel is "shape type text box" then return 17
    if shapeLabel is "shape type script anchor" then return 18
    if shapeLabel is "shape type table" then return 19
    if shapeLabel is "shape type canvas" then return 20
    if shapeLabel is "shape type diagram" then return 21
    if shapeLabel is "shape type ink" then return 22
    if shapeLabel is "shape type ink comment" then return 23
    if shapeLabel is "shape type smartart graphic" then return 24
    if shapeLabel is "shape type slicer" then return 25
    if shapeLabel is "shape type web video" then return 26
    if shapeLabel is "shape type content application" then return 27
    if shapeLabel is "shape type graphic" then return 28
    if shapeLabel is "shape type linked graphic" then return 29
    if shapeLabel is "shape type 3d model" then return 30
    if shapeLabel is "shape type linked 3d model" then return 31
    return "unsupported"
end shapeTypeNumber

on findExactPresentationIndex(expectedPath)
    tell application "Microsoft PowerPoint"
        set hitIndexes to {}
        repeat with presentationIndex from 1 to (count of presentations)
            try
                considering case
                    if (full name of presentation presentationIndex as text) is expectedPath then set end of hitIndexes to presentationIndex
                end considering
            end try
        end repeat
        if (count of hitIndexes) is not 1 then error "exact_path_resolution_failed" number 17001
        return item 1 of hitIndexes as integer
    end tell
end findExactPresentationIndex

on findExactShapeIndex(presentationIndex, slideIndex, expectedShapeName)
    set hitIndexes to {}
    tell application "Microsoft PowerPoint"
        set targetSlide to slide slideIndex of presentation presentationIndex
        repeat with shapeIndex from 1 to (count of shapes of targetSlide)
            if (name of shape shapeIndex of targetSlide as text) is expectedShapeName then set end of hitIndexes to shapeIndex
        end repeat
    end tell
    if (count of hitIndexes) is not 1 then error "fixture_shape_resolution_failed" number 17040
    return item 1 of hitIndexes as integer
end findExactShapeIndex

on run argv
    if (count of argv) is not 2 then error "invalid_argument_count" number 17000
    set expectedPath to item 1 of argv as text
    set stageName to item 2 of argv as text
    if not my isAllowedStage(stageName) then error "invalid_phase0_stage" number 17041
    log "GORDEN_PHASE0\tSTART\t" & stageName

    tell application "Microsoft PowerPoint"
        if stageName is "open" then
            open POSIX file expectedPath
            set targetPresentationIndex to my findExactPresentationIndex(expectedPath)
            set resultText to "opened"
        else
            open POSIX file expectedPath
            set targetPresentationIndex to my findExactPresentationIndex(expectedPath)
            set targetPresentation to presentation targetPresentationIndex
            if stageName is "path" then
                set resultText to (full name of targetPresentation as text) & tab & (saved of targetPresentation as text)
            else if stageName is "slide" then
                set targetSlide to slide 1 of targetPresentation
                set resultText to (count of slides of targetPresentation as text) & tab & (slide index of targetSlide as text) & tab & (slide ID of targetSlide as text)
            else if stageName is "page_setup" then
                set targetSlide to slide 1 of targetPresentation
                set resultText to (slide width of page setup of targetPresentation as text) & tab & (width of custom layout of targetSlide as text) & tab & (height of custom layout of targetSlide as text)
            else if stageName is "shape" then
                set targetSlide to slide 1 of targetPresentation
                set targetShapeIndex to my findExactShapeIndex(targetPresentationIndex, 1, "Gorden_Phase0_TextCard")
                set targetShape to shape targetShapeIndex of targetSlide
                set resultText to (count of shapes of targetSlide as text) & tab & (name of targetShape as text) & tab & (my shapeTypeNumber(shape type of targetShape) as text) & tab & (left position of targetShape as text) & tab & (top of targetShape as text) & tab & (width of targetShape as text) & tab & (height of targetShape as text) & tab & (rotation of targetShape as text) & tab & (visible of targetShape as text) & tab & (z order position of targetShape as text)
            else if stageName is "text" then
                set targetSlide to slide 1 of targetPresentation
                set targetShapeIndex to my findExactShapeIndex(targetPresentationIndex, 1, "Gorden_Phase0_TextCard")
                set targetShape to shape targetShapeIndex of targetSlide
                set targetRange to text range of text frame of targetShape
                set targetFont to font of targetRange
                set resultText to (has text frame of targetShape as text) & tab & (has text of text frame of targetShape as text) & tab & (content of targetRange as text) & tab & (font name of targetFont as text) & tab & (font size of targetFont as text) & tab & (bold of targetFont as text) & tab & (italic of targetFont as text)
            else if stageName is "run" then
                set targetSlide to slide 1 of targetPresentation
                set targetShapeIndex to my findExactShapeIndex(targetPresentationIndex, 1, "Gorden_Phase0_TextCard")
                set targetShape to shape targetShapeIndex of targetSlide
                set targetRange to text range of text frame of targetShape
                set characterCount to count of characters of targetRange
                if characterCount > 256 then error "phase0_run_fixture_too_large" number 17042
                set runFragments to {}
                repeat with characterRange in characters of targetRange
                    set characterFont to font of characterRange
                    set end of runFragments to (content of characterRange as text) & "|" & (font name of characterFont as text) & "|" & (font size of characterFont as text) & "|" & (bold of characterFont as text) & "|" & (italic of characterFont as text) & "|" & my rgbText(font color of characterFont)
                end repeat
                set AppleScript's text item delimiters to linefeed
                set joinedRuns to runFragments as text
                set AppleScript's text item delimiters to ""
                set resultText to (characterCount as text) & tab & joinedRuns
            else if stageName is "fill" then
                set targetSlide to slide 1 of targetPresentation
                set targetShapeIndex to my findExactShapeIndex(targetPresentationIndex, 1, "Gorden_Phase0_TextCard")
                set targetShape to shape targetShapeIndex of targetSlide
                set targetFill to fill format of targetShape
                set resultText to (visible of targetFill as text) & tab & (fill format type of targetFill as text) & tab & my rgbText(fore color of targetFill) & tab & (transparency of targetFill as text)
            else if stageName is "line" then
                set targetSlide to slide 1 of targetPresentation
                set targetShapeIndex to my findExactShapeIndex(targetPresentationIndex, 1, "Gorden_Phase0_TextCard")
                set targetShape to shape targetShapeIndex of targetSlide
                set targetLine to line format of targetShape
                set resultText to my rgbText(fore color of targetLine) & tab & (transparency of targetLine as text) & tab & (line weight of targetLine as text)
            else if stageName is "group" then
                set targetSlide to slide 1 of targetPresentation
                set targetGroupIndex to my findExactShapeIndex(targetPresentationIndex, 1, "Gorden_Phase0_Group")
                set targetGroup to shape targetGroupIndex of targetSlide
                set groupTypeValue to my shapeTypeNumber(shape type of targetGroup)
                if groupTypeValue is not 6 then error "group_type_changed" number 17070
                set beforeCount to count of shapes of targetSlide
                set ungroupedRange to ungroup targetGroup
                set childAIndex to my findExactShapeIndex(targetPresentationIndex, 1, "Gorden_Phase0_GroupChild_A")
                set childBIndex to my findExactShapeIndex(targetPresentationIndex, 1, "Gorden_Phase0_GroupChild_B")
                if (shape type of shape childAIndex of targetSlide as text) is "shape type group" then error "nested_group_unsupported" number 17070
                if (shape type of shape childBIndex of targetSlide as text) is "shape type group" then error "nested_group_unsupported" number 17070
                if (count of shapes of targetSlide) is not (beforeCount + 1) then error "group_child_diff_ambiguous" number 17075
                set resultText to (groupTypeValue as text) & tab & "2" & tab & "Gorden_Phase0_GroupChild_A,Gorden_Phase0_GroupChild_B"
            else if stageName is "close" then
                close targetPresentation saving no
            end if
        end if
    end tell
    if stageName is "close" then
        set resultText to "close_requested"
    end if
    log "GORDEN_PHASE0\tPASS\t" & stageName
    return "PHASE0" & tab & stageName & tab & resultText
end run
'''


class Runner(Protocol):
    def run(
        self, script: str, args: Sequence[str], timeout: int = 120
    ) -> Any: ...


@dataclass(frozen=True)
class FileFingerprint:
    sha256: str
    size: int
    mtime_ns: int
    device: int
    inode: int
    ctime_ns: int


class AdapterFailure(RuntimeError):
    def __init__(self, code: str, message: str, **details: Any) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details


@dataclass(frozen=True)
class OsaScriptResult:
    returncode: int
    stdout: bytes
    stderr: bytes
    timed_out: bool = False
    output_limited: bool = False


def _terminate_process_group(process: subprocess.Popen[bytes]) -> None:
    """Terminate only the isolated osascript process group."""

    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=0.5)
        return
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=0.5)
    except subprocess.TimeoutExpired:
        pass


class OsaScriptRunner:
    """Execute only fixed module templates with bounded time and output."""

    def run(
        self, script: str, args: Sequence[str], timeout: int = 120
    ) -> OsaScriptResult:
        timeout_seconds = float(timeout)
        if timeout_seconds <= 0:
            raise ValueError("timeout must be positive")
        process = subprocess.Popen(
            ["/usr/bin/osascript", "-", *[str(item) for item in args]],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env={
                "HOME": str(Path.home()),
                "LANG": os.environ.get("LANG", "C.UTF-8"),
                "PATH": "/usr/bin:/bin",
                "http_proxy": "",
                "https_proxy": "",
                "HTTP_PROXY": "",
                "HTTPS_PROXY": "",
                "NO_PROXY": "*",
            },
            shell=False,
            close_fds=True,
            start_new_session=True,
        )
        stdout_parts: list[bytes] = []
        stderr_parts: list[bytes] = []
        total_bytes = 0
        output_limited = threading.Event()
        lock = threading.Lock()

        def read_stream(stream: Any, destination: list[bytes]) -> None:
            nonlocal total_bytes
            while True:
                chunk = stream.read(16 * 1024)
                if not chunk:
                    return
                with lock:
                    remaining = MAX_OSASCRIPT_OUTPUT_BYTES - total_bytes
                    if remaining > 0:
                        accepted = chunk[:remaining]
                        destination.append(accepted)
                        total_bytes += len(accepted)
                    if len(chunk) > max(remaining, 0):
                        output_limited.set()
                        return

        readers = [
            threading.Thread(target=read_stream, args=(process.stdout, stdout_parts), daemon=True),
            threading.Thread(target=read_stream, args=(process.stderr, stderr_parts), daemon=True),
        ]
        for reader in readers:
            reader.start()
        try:
            if process.stdin is not None:
                process.stdin.write(script.encode("utf-8"))
                process.stdin.close()
        except (BrokenPipeError, OSError):
            pass

        deadline = time.monotonic() + timeout_seconds
        timed_out = False
        while process.poll() is None:
            if output_limited.is_set():
                _terminate_process_group(process)
                break
            if time.monotonic() >= deadline:
                timed_out = True
                _terminate_process_group(process)
                break
            time.sleep(0.01)
        for reader in readers:
            reader.join(timeout=0.5)
        return OsaScriptResult(
            returncode=process.returncode if process.returncode is not None else -signal.SIGKILL,
            stdout=b"".join(stdout_parts),
            stderr=b"".join(stderr_parts),
            timed_out=timed_out,
            output_limited=output_limited.is_set(),
        )


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _parser_compiler_identity() -> dict[str, Any]:
    """Bind host evidence to the exact adapter and parser runtime."""

    return {
        "id": PARSER_COMPILER_ID,
        "adapter_source_sha256": _sha256(Path(__file__).resolve()),
        "snapshot_schema": SNAPSHOT_SCHEMA_VERSION,
        "patch_schema": PATCH_SCHEMA_VERSION,
        "snapshot_parser": "_parse_snapshot_output",
        "patch_compiler": "_validate_patch_payload",
        "python_implementation": sys.implementation.name,
        "python_cache_tag": sys.implementation.cache_tag,
        "python_version": [
            sys.version_info.major,
            sys.version_info.minor,
            sys.version_info.micro,
        ],
    }


def _sdef_capability_gaps(path: Path) -> list[str]:
    """Return missing class-scoped SDEF terms using XML structure, not text hits."""

    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as exc:
        raise AdapterFailure("sdef_unreadable", f"PowerPoint SDEF is not valid XML: {exc}") from exc

    classes: dict[str, ET.Element] = {}
    for element in root.iter("class"):
        name = element.get("name")
        if isinstance(name, str) and name not in classes:
            classes[name] = element

    missing: list[str] = []
    for class_name, required in REQUIRED_SDEF_PROPERTIES.items():
        class_element = classes.get(class_name)
        if class_element is None:
            missing.append(f"class:{class_name}")
            continue
        available = {
            str(child.get("name"))
            for child in class_element.findall("property")
            if child.get("name") is not None
        }
        missing.extend(
            f"property:{class_name}.{property_name}"
            for property_name in sorted(required - available)
        )
    for class_name, required in REQUIRED_SDEF_ELEMENTS.items():
        class_element = classes.get(class_name)
        if class_element is None:
            continue
        available = {
            str(child.get("type"))
            for child in class_element.findall("element")
            if child.get("type") is not None
        }
        missing.extend(
            f"element:{class_name}.{element_name}"
            for element_name in sorted(required - available)
        )
    return missing


def _fingerprint(path: Path) -> FileFingerprint:
    lexical = Path(os.path.abspath(os.fspath(path.expanduser())))
    try:
        initial = os.lstat(lexical)
    except OSError as exc:
        raise AdapterFailure("source_unreadable", f"Source cannot be inspected securely: {exc}") from exc
    if stat.S_ISLNK(initial.st_mode) or not stat.S_ISREG(initial.st_mode):
        raise AdapterFailure("source_symlink_denied", "Source must remain a regular non-symlink file.")
    expected_identity = (
        initial.st_dev,
        initial.st_ino,
        initial.st_size,
        initial.st_mtime_ns,
        initial.st_ctime_ns,
    )
    fd: int | None = None
    digest = hashlib.sha256()
    try:
        fd = os.open(lexical, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        opened = os.fstat(fd)
        opened_identity = (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        )
        if opened_identity != expected_identity:
            raise AdapterFailure("source_changed", "Source changed before hashing.")
        while chunk := os.read(fd, 1024 * 1024):
            digest.update(chunk)
        final = os.fstat(fd)
    except OSError as exc:
        raise AdapterFailure("source_unreadable", f"Source cannot be hashed securely: {exc}") from exc
    finally:
        if fd is not None:
            os.close(fd)
    try:
        path_after = os.lstat(lexical)
    except OSError as exc:
        raise AdapterFailure("source_changed", f"Source disappeared while hashing: {exc}") from exc
    final_identity = (
        final.st_dev,
        final.st_ino,
        final.st_size,
        final.st_mtime_ns,
        final.st_ctime_ns,
    )
    path_identity = (
        path_after.st_dev,
        path_after.st_ino,
        path_after.st_size,
        path_after.st_mtime_ns,
        path_after.st_ctime_ns,
    )
    if (
        final_identity != expected_identity
        or path_identity != expected_identity
        or stat.S_ISLNK(path_after.st_mode)
        or not stat.S_ISREG(path_after.st_mode)
    ):
        raise AdapterFailure("source_changed", "Source bytes or identity changed while hashing.")
    return FileFingerprint(
        digest.hexdigest(),
        final.st_size,
        final.st_mtime_ns,
        final.st_dev,
        final.st_ino,
        final.st_ctime_ns,
    )


def _same_file_fingerprint(before: FileFingerprint, after: FileFingerprint) -> bool:
    return before == after


def _fingerprint_evidence(value: FileFingerprint) -> dict[str, Any]:
    return {
        "sha256": value.sha256,
        "size": value.size,
        "mtime_ns": value.mtime_ns,
        "ctime_ns": value.ctime_ns,
        "device": value.device,
        "inode": value.inode,
    }


def _blocker(code: str, message: str, **details: Any) -> dict[str, Any]:
    result: dict[str, Any] = {"code": code, "message": message}
    if details:
        result["details"] = details
    return result


def _blocked(code: str, message: str, **details: Any) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "host": "powerpoint",
        "status": "blocked",
        "blockers": [_blocker(code, message, **details)],
    }


def _operation_host_binding(identity: Mapping[str, Any]) -> dict[str, Any]:
    """Copy the exact host authority used by one operation into its result."""

    binding = {field: identity.get(field) for field in _OPERATION_BINDING_FIELDS}
    if binding["backend_id"] != BACKEND_ID:
        raise AdapterFailure(
            "host_backend_mismatch",
            "PowerPoint operation baseline identifies an unexpected backend.",
        )
    if not isinstance(binding["host_version"], str) or not binding["host_version"].strip():
        raise AdapterFailure("host_version_missing", "PowerPoint operation baseline lacks a host version.")
    fingerprint = binding["capability_fingerprint"]
    if not isinstance(fingerprint, str) or re.fullmatch(r"[0-9a-f]{64}", fingerprint) is None:
        raise AdapterFailure(
            "capability_fingerprint_missing",
            "PowerPoint operation baseline lacks a capability fingerprint.",
        )
    return binding


def _assert_result_host_binding(
    result: Mapping[str, Any],
    identity: Mapping[str, Any],
) -> None:
    expected = _operation_host_binding(identity)
    changed = [field for field, value in expected.items() if result.get(field) != value]
    if changed:
        raise AdapterFailure(
            "operation_host_binding_mismatch",
            "PowerPoint result is not bound to the operation's host authority.",
            changed_fields=changed,
        )


def _cleanup_finished_safely(cleanup: Mapping[str, Any] | None) -> bool:
    return bool(
        cleanup
        and cleanup.get("status") in {"closed", "not_open", "not_running"}
        and cleanup.get("session_removed") is True
    )


def _attach_staged_cleanup(
    result: dict[str, Any],
    cleanup: Mapping[str, Any] | None,
) -> dict[str, Any]:
    if cleanup is None:
        return result
    cleanup_copy = dict(cleanup)
    if _cleanup_finished_safely(cleanup_copy):
        if result.get("status") == "blocked":
            output = dict(result)
            output["staged_cleanup"] = cleanup_copy
            return output
        return result

    cleanup_blocker = _blocker(
        "staged_cleanup_failed",
        "The exact private PowerPoint staging presentation could not be closed and removed safely.",
        cleanup=cleanup_copy,
    )
    if result.get("status") == "blocked":
        output = dict(result)
        output["blockers"] = [*list(result.get("blockers") or []), cleanup_blocker]
        output["staged_cleanup"] = cleanup_copy
        return output
    return {
        **_blocked(
            "staged_cleanup_failed",
            "The exact private PowerPoint staging presentation could not be closed and removed safely.",
            cleanup=cleanup_copy,
        ),
        "operation_result": result,
        "staged_cleanup": cleanup_copy,
    }


def _command_output(argv: Sequence[str], timeout: int = 10) -> tuple[int, str, str]:
    try:
        completed = subprocess.run(
            list(argv),
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)
    return completed.returncode, completed.stdout, completed.stderr


def _default_process_probe() -> bool:
    return _command_output(["/usr/bin/pgrep", "-x", "Microsoft PowerPoint"])[0] == 0


def _default_file_handle_probe(path: Path) -> bool:
    """Return whether one exact path is held open; fail closed on lsof errors."""

    return_code, _, stderr = _command_output(
        ["/usr/sbin/lsof", "-Fn", "--", str(path)], timeout=5
    )
    if return_code == 0:
        return True
    if return_code == 1:
        return False
    raise AdapterFailure(
        "cleanup_file_handle_probe_failed",
        "The exact staged-path file-handle state could not be verified.",
        path=str(path),
        returncode=return_code,
        stderr=stderr[-1000:],
    )


def _phase0_marker_evidence(
    script: str,
    args: Sequence[str],
    stdout: bytes,
    stderr: bytes,
) -> dict[str, Any] | None:
    """Keep only constant Phase 0 boundary markers from partial runner output."""

    if "GORDEN_FIXED_TEMPLATE:powerpoint-phase0-one-stage-v1" not in script:
        return None
    if len(args) != 2 or args[1] not in PHASE0_STAGE_SET:
        return None
    stage = str(args[1])
    combined = (stdout + b"\n" + stderr).decode("utf-8", errors="replace")
    start_marker = f"GORDEN_PHASE0\\tSTART\\t{stage}"
    pass_marker = f"GORDEN_PHASE0\\tPASS\\t{stage}"
    return {
        "stage": stage,
        "start_seen": start_marker in combined,
        "pass_seen": pass_marker in combined,
    }


def _invoke_runner(
    runner: Runner | Callable[..., Any],
    script: str,
    args: Sequence[str],
    *,
    timeout: int = 120,
) -> str:
    try:
        if hasattr(runner, "run"):
            raw = runner.run(script, list(args), timeout=timeout)  # type: ignore[attr-defined]
        else:
            raw = runner(script, list(args), timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout if isinstance(exc.stdout, bytes) else b""
        stderr = exc.stderr if isinstance(exc.stderr, bytes) else b""
        marker = _phase0_marker_evidence(script, args, stdout, stderr)
        raise AdapterFailure(
            "applescript_timeout",
            "PowerPoint automation exceeded its fixed timeout.",
            **({"phase0_marker": marker} if marker is not None else {}),
        ) from exc
    except Exception as exc:  # mocked and real runner failures share one safe surface
        raise AdapterFailure("applescript_runner_failed", str(exc)) from exc

    if isinstance(raw, str):
        stdout_bytes = raw.encode("utf-8")
        stderr_bytes = b""
        return_code = 0
        timed_out = False
        output_limited = False
    if isinstance(raw, Mapping):
        return_code = int(raw.get("returncode", 0))
        raw_stdout = raw.get("stdout", b"")
        raw_stderr = raw.get("stderr", b"")
        timed_out = bool(raw.get("timed_out", False))
        output_limited = bool(raw.get("output_limited", False))
    elif not isinstance(raw, str):
        return_code = int(getattr(raw, "returncode", 0))
        raw_stdout = getattr(raw, "stdout", b"")
        raw_stderr = getattr(raw, "stderr", b"")
        timed_out = bool(getattr(raw, "timed_out", False))
        output_limited = bool(getattr(raw, "output_limited", False))
    if not isinstance(raw, str):
        stdout_bytes = raw_stdout if isinstance(raw_stdout, bytes) else str(raw_stdout).encode("utf-8")
        stderr_bytes = raw_stderr if isinstance(raw_stderr, bytes) else str(raw_stderr).encode("utf-8")
    if timed_out:
        marker = _phase0_marker_evidence(
            script,
            args,
            stdout_bytes,
            stderr_bytes,
        )
        raise AdapterFailure(
            "applescript_timeout",
            "PowerPoint automation exceeded its fixed timeout.",
            **({"phase0_marker": marker} if marker is not None else {}),
        )
    if output_limited or len(stdout_bytes) + len(stderr_bytes) > MAX_OSASCRIPT_OUTPUT_BYTES:
        raise AdapterFailure(
            "applescript_output_limit",
            "PowerPoint automation exceeded the combined stdout/stderr limit.",
            limit_bytes=MAX_OSASCRIPT_OUTPUT_BYTES,
        )
    try:
        stdout = stdout_bytes.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise AdapterFailure(
            "applescript_output_encoding",
            "PowerPoint automation stdout was not valid UTF-8.",
        ) from exc
    stderr = stderr_bytes.decode("utf-8", errors="replace")
    if return_code != 0:
        if "-9074" in stderr:
            raise AdapterFailure(
                "powerpoint_file_authorization_denied",
                "PowerPoint denied access to a file used by the fixed automation template.",
                returncode=return_code,
                office_error=-9074,
                stderr=stderr[-2000:],
            )
        raise AdapterFailure(
            "powerpoint_automation_failed",
            "PowerPoint rejected a fixed automation template.",
            returncode=return_code,
            stderr=stderr[-2000:],
        )
    return stdout.rstrip("\r\n")


def _unescape_field(value: str) -> str:
    output: list[str] = []
    index = 0
    while index < len(value):
        if value[index] != "\\" or index + 1 >= len(value):
            output.append(value[index])
            index += 1
            continue
        code = value[index + 1]
        output.append({"t": "\t", "r": "\r", "n": "\n", "\\": "\\"}.get(code, code))
        index += 2
    return "".join(output)


def _string_field(value: str) -> str:
    """Decode a textual field without guessing from its characters."""

    return _unescape_field(value)


def _number_field(value: str) -> int | float | str:
    value = _unescape_field(value)
    if value in {"unsupported", "not_applicable"}:
        return value
    try:
        number = float(value)
    except ValueError:
        return "unsupported"
    if not math.isfinite(number):
        return "unsupported"
    if number.is_integer():
        return int(number)
    return number


def _integer_field(value: str) -> int | str:
    parsed = _number_field(value)
    if isinstance(parsed, int) and not isinstance(parsed, bool):
        return parsed
    if parsed in {"unsupported", "not_applicable"}:
        return parsed
    return "unsupported"


def _integer_record_field(value: str, field: str) -> int:
    parsed = _integer_field(value)
    if isinstance(parsed, int) and not isinstance(parsed, bool):
        return parsed
    raise AdapterFailure(
        "invalid_snapshot_value",
        f"{field} must be an integer in PowerPoint snapshot output.",
    )


def _boolean_field(value: str) -> bool | str:
    decoded = _unescape_field(value)
    if decoded in {"unsupported", "not_applicable"}:
        return decoded
    if decoded.lower() == "true":
        return True
    if decoded.lower() == "false":
        return False
    return "unsupported"


def _enum_field(value: str) -> int | float | str:
    decoded = _unescape_field(value)
    if decoded in {"unsupported", "not_applicable"}:
        return decoded
    try:
        number = float(decoded)
    except ValueError:
        return decoded
    if not math.isfinite(number):
        return "unsupported"
    return int(number) if number.is_integer() else number


def _shape_fingerprint(shape: Mapping[str, Any]) -> str:
    fields = {
        "page": shape.get("page"),
        "name": shape.get("name"),
        "shape_type": shape.get("shape_type"),
        "geometry": shape.get("geometry"),
        "visible": shape.get("visible"),
        "z_order": shape.get("z_order"),
        "text": shape.get("text"),
        "fill": shape.get("fill"),
        "line": shape.get("line"),
        "picture": shape.get("picture"),
        "media": shape.get("media"),
        "group": shape.get("group"),
    }
    payload = json.dumps(fields, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _parse_inventory(output: str) -> list[dict[str, Any]]:
    documents: list[dict[str, Any]] = []
    for line in output.splitlines():
        parts = line.split("\t")
        if len(parts) != 3 or parts[0] != "DOC":
            raise AdapterFailure("invalid_inventory_output", "Unexpected inventory response.")
        documents.append(
            {
                "full_path": _unescape_field(parts[1]),
                "saved": parts[2].strip().lower() == "true",
            }
        )
    return documents


def _points_to_emu(value: Any) -> Any:
    if value in {"unsupported", "not_applicable"}:
        return value
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "unsupported"
    number = float(value)
    if not math.isfinite(number):
        return "unsupported"
    return int(round(number * POINT_TO_EMU))


def _rgb_field(value: Any) -> Any:
    if value in {"unsupported", "not_applicable"}:
        return value
    if not isinstance(value, str):
        return "unsupported"
    parts = value.split(",")
    if len(parts) != 3:
        return "unsupported"
    try:
        channels = [int(item) for item in parts]
    except ValueError:
        return "unsupported"
    return channels if all(0 <= item <= 255 for item in channels) else "unsupported"


def _unsupported_fields(value: Any, prefix: str = "") -> list[str]:
    fields: list[str] = []
    if value == "unsupported":
        return [prefix or "$."]
    if isinstance(value, Mapping):
        for key, item in value.items():
            child = f"{prefix}.{key}" if prefix else str(key)
            fields.extend(_unsupported_fields(item, child))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            fields.extend(_unsupported_fields(item, f"{prefix}[{index}]"))
    return fields


def _parse_snapshot_output(
    output: str,
    *,
    pptx_path: Path,
    pptx_sha256: str,
    host_version: str,
    capability_fingerprint: str,
) -> dict[str, Any]:
    lines = output.splitlines()
    if not lines:
        raise AdapterFailure("empty_snapshot", "PowerPoint returned no snapshot data.")

    header = lines[0].split("\t")
    if len(header) != 5 or header[0] != "PRESENTATION":
        raise AdapterFailure("invalid_snapshot_header", "Unexpected snapshot header.")

    slide_width_points = _number_field(header[3])
    slide_height_points = _number_field(header[4])
    width_emu = _points_to_emu(slide_width_points)
    height_emu = _points_to_emu(slide_height_points)
    slides: dict[int, dict[str, Any]] = {}
    shapes: dict[tuple[int, int], dict[str, Any]] = {}
    for line in lines[1:]:
        parts = line.split("\t")
        if not parts:
            continue
        if parts[0] == "SLIDE":
            if len(parts) != 4:
                raise AdapterFailure("invalid_slide_record", "Malformed slide record.")
            slide_index = _integer_record_field(parts[1], "slide.page")
            if slide_index in slides:
                raise AdapterFailure("duplicate_slide_record", "Snapshot repeated a slide page.")
            slides[slide_index] = {
                "page": slide_index,
                "slide_id": _integer_field(parts[2]),
                "name": _string_field(parts[3]),
                "width_emu": width_emu,
                "height_emu": height_emu,
                "shapes": [],
            }
        elif parts[0] == "SHAPE":
            if len(parts) != 35:
                raise AdapterFailure("invalid_shape_record", "Malformed shape record.")
            slide_index = _integer_record_field(parts[1], "shape.page")
            if slide_index not in slides:
                raise AdapterFailure("orphan_shape_record", "Shape appeared before its slide.")
            shape_index = _integer_record_field(parts[2], "shape.index")
            shape_type = _enum_field(parts[4])
            text_value = _string_field(parts[12])
            text_runs_status = _enum_field(parts[28])
            child_value = _boolean_field(parts[33])
            group_children = _integer_field(parts[34])
            runs: Any = [] if text_runs_status == "passed" else text_runs_status
            uniform_font = {
                "family": _string_field(parts[13]),
                "size_pt": _number_field(parts[14]),
                "bold": _boolean_field(parts[15]),
                "italic": _boolean_field(parts[16]),
            }
            text = {
                "content": text_value,
                "runs": "not_applicable" if text_value == "not_applicable" else runs,
                "uniform_font": (
                    "not_applicable" if text_value == "not_applicable" else uniform_font
                ),
            }
            fill = {
                "visible": _boolean_field(parts[21]),
                "type": _enum_field(parts[22]),
                "color_rgb": _rgb_field(_string_field(parts[23])),
                "transparency_percent": _number_field(parts[24]),
            }
            line = {
                "color_rgb": _rgb_field(_string_field(parts[25])),
                "transparency_percent": _number_field(parts[26]),
                "weight_pt": _number_field(parts[27]),
            }
            crop_points = {
                "left": _number_field(parts[17]),
                "top": _number_field(parts[18]),
                "right": _number_field(parts[19]),
                "bottom": _number_field(parts[20]),
            }
            raw_media = {
                "type": _enum_field(parts[29]),
                "file_name": _string_field(parts[30]),
                "linked": _boolean_field(parts[31]),
                "embedded": _boolean_field(parts[32]),
            }
            media = (
                raw_media
                if shape_type == 16
                else {
                    "type": "not_applicable",
                    "file_name": "not_applicable",
                    "linked": "not_applicable",
                    "embedded": "not_applicable",
                }
            )
            group = {
                "is_child": child_value,
                "parent": "unsupported" if child_value is True else "not_applicable",
                "children_count": group_children if shape_type == 6 else "not_applicable",
            }
            shape = {
                "page": slide_index,
                "shape_index": shape_index,
                "name": _string_field(parts[3]),
                "shape_type": shape_type,
                "geometry": {
                    "x_emu": _points_to_emu(_number_field(parts[5])),
                    "y_emu": _points_to_emu(_number_field(parts[6])),
                    "width_emu": _points_to_emu(_number_field(parts[7])),
                    "height_emu": _points_to_emu(_number_field(parts[8])),
                    "rotation_deg": _number_field(parts[9]),
                },
                "visible": _boolean_field(parts[10]),
                "z_order": _integer_field(parts[11]),
                "text": text,
                "fill": fill,
                "line": line,
                "picture": {
                    "crop_fraction": (
                        crop_points if shape_type in {11, 13} else "not_applicable"
                    ),
                },
                "group": group,
                "media": media,
                "host_extensions": {
                    "ooxml_id": "unsupported",
                    "raw_media": raw_media,
                },
            }
            shape["fingerprint"] = _shape_fingerprint(shape)
            slides[slide_index]["shapes"].append(shape)
            shapes[(slide_index, shape_index)] = shape
        elif parts[0] == "TEXT_RUN":
            if len(parts) != 10:
                raise AdapterFailure("invalid_text_run_record", "Malformed text run record.")
            slide_index = _integer_record_field(parts[1], "text_run.page")
            shape_index = _integer_record_field(parts[2], "text_run.shape_index")
            shape = shapes.get((slide_index, shape_index))
            if shape is None:
                raise AdapterFailure("orphan_text_run_record", "Text run appeared before its shape.")
            text = shape["text"]
            runs = text.get("runs")
            if not isinstance(runs, list):
                raise AdapterFailure("unexpected_text_run_record", "Text run was emitted for an unsupported text shape.")
            runs.append(
                {
                    "start": _integer_record_field(parts[3], "text_run.start"),
                    "length": 1,
                    "text": _string_field(parts[4]),
                    "font_family": _string_field(parts[5]),
                    "font_size_pt": _number_field(parts[6]),
                    "bold": _boolean_field(parts[7]),
                    "italic": _boolean_field(parts[8]),
                    "color_rgb": _rgb_field(_string_field(parts[9])),
                }
            )
        else:
            raise AdapterFailure("unknown_snapshot_record", "Unexpected snapshot record type.")

    for shape in shapes.values():
        text = shape["text"]
        if text["content"] not in {"unsupported", "not_applicable", ""} and text["runs"] == []:
            text["runs"] = "unsupported"
        shape["fingerprint"] = _shape_fingerprint(shape)

    result = {
        "schema_version": SNAPSHOT_SCHEMA_VERSION,
        "host": "powerpoint",
        "status": "passed",
        "captured_at": _utc_now(),
        "pptx_path": str(pptx_path),
        "pptx_sha256": pptx_sha256,
        "host_version": host_version,
        "capability_fingerprint": capability_fingerprint,
        "presentation": {
            "slide_count": _integer_field(header[2]),
            "width_emu": width_emu,
            "height_emu": height_emu,
        },
        "slides": [slides[key] for key in sorted(slides)],
    }
    result["unsupported_fields"] = _unsupported_fields(result)
    unsupported = _critical_unsupported(result)
    if unsupported:
        result["status"] = "unsupported"
        result["unsupported_critical"] = unsupported
    return result


def _parse_group_links(output: str) -> list[dict[str, Any]]:
    links: list[dict[str, Any]] = []
    seen: set[tuple[int, str]] = set()
    for line in output.splitlines():
        parts = line.split("\t")
        if len(parts) < 5 or parts[0] != "GROUP_LINK":
            raise AdapterFailure(
                "invalid_group_link_output",
                "PowerPoint returned a malformed fixed group-link record.",
            )
        page = _integer_record_field(parts[1], "group_link.page")
        parent = _string_field(parts[2])
        child_count = _integer_record_field(parts[3], "group_link.children_count")
        children = [_string_field(value) for value in parts[4:]]
        if (
            not parent
            or child_count < 1
            or len(children) != child_count
            or any(not child for child in children)
            or len(set(children)) != len(children)
            or (page, parent) in seen
        ):
            raise AdapterFailure(
                "invalid_group_link_output",
                "PowerPoint returned inconsistent fixed group-link data.",
            )
        seen.add((page, parent))
        links.append(
            {
                "page": page,
                "parent": parent,
                "children": children,
            }
        )
    return links


def _refresh_snapshot_status(snapshot: dict[str, Any]) -> dict[str, Any]:
    snapshot["unsupported_fields"] = _unsupported_fields(snapshot)
    unsupported = _critical_unsupported(snapshot)
    if unsupported:
        snapshot["status"] = "unsupported"
        snapshot["unsupported_critical"] = unsupported
    else:
        snapshot["status"] = "passed"
        snapshot.pop("unsupported_critical", None)
    return snapshot


def _merge_group_children_snapshot(
    primary: Mapping[str, Any],
    flattened: Mapping[str, Any],
    links: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Merge temporary native ungroup evidence back into the group graph."""

    merged = json.loads(json.dumps(primary, ensure_ascii=False))
    merged_slides = {
        slide.get("page"): slide for slide in merged.get("slides", [])
    }
    flattened_slides = {
        slide.get("page"): slide for slide in flattened.get("slides", [])
    }
    links_by_parent = {
        (int(link["page"]), str(link["parent"])): list(link["children"])
        for link in links
    }
    expected_groups = {
        (int(slide["page"]), str(shape["name"]))
        for slide in merged.get("slides", [])
        for shape in slide.get("shapes", [])
        if shape.get("shape_type") == 6
    }
    if expected_groups != set(links_by_parent):
        raise AdapterFailure(
            "group_link_coverage_mismatch",
            "Native group-link evidence did not cover every top-level group exactly once.",
        )

    used_children: set[tuple[int, str]] = set()
    for page, merged_slide in merged_slides.items():
        flattened_slide = flattened_slides.get(page)
        if flattened_slide is None:
            raise AdapterFailure(
                "group_flatten_page_missing",
                "Flattened native snapshot omitted a slide.",
                page=page,
            )
        flat_names: dict[str, list[Mapping[str, Any]]] = {}
        for shape in flattened_slide.get("shapes", []):
            flat_names.setdefault(str(shape.get("name")), []).append(shape)

        next_shape_index = max(
            [int(shape.get("shape_index", 0)) for shape in merged_slide.get("shapes", [])]
            or [0]
        ) + 1
        rebuilt: list[dict[str, Any]] = []
        for shape in merged_slide.get("shapes", []):
            rebuilt.append(shape)
            if shape.get("shape_type") != 6:
                continue
            parent = str(shape.get("name"))
            children = links_by_parent[(int(page), parent)]
            if shape.get("group", {}).get("children_count") != len(children):
                raise AdapterFailure(
                    "group_children_count_mismatch",
                    "Native group children_count disagreed with direct child enumeration.",
                    page=page,
                    parent=parent,
                )
            for child_order, child_name in enumerate(children, start=1):
                child_key = (int(page), child_name)
                hits = flat_names.get(child_name, [])
                if len(hits) != 1 or child_key in used_children:
                    raise AdapterFailure(
                        "group_child_resolution_failed",
                        "A native group child was missing or ambiguous after temporary ungroup.",
                        page=page,
                        parent=parent,
                        child=child_name,
                        matches=len(hits),
                    )
                child = json.loads(json.dumps(hits[0], ensure_ascii=False))
                if child.get("shape_type") == 6:
                    raise AdapterFailure(
                        "nested_group_unsupported",
                        "Nested groups are not yet supported by the fixed native snapshot producer.",
                    )
                child["shape_index"] = next_shape_index
                next_shape_index += 1
                child["z_order"] = child_order
                child["group"] = {
                    "is_child": True,
                    "parent": parent,
                    "children_count": "not_applicable",
                }
                child["fingerprint"] = _shape_fingerprint(child)
                rebuilt.append(child)
                used_children.add(child_key)
        merged_slide["shapes"] = rebuilt

    merged["group_evidence"] = {
        "method": "temporary_native_ungroup_without_save",
        "group_count": len(expected_groups),
    }
    return _refresh_snapshot_status(merged)


def _critical_unsupported(snapshot: Mapping[str, Any]) -> list[str]:
    unsupported: list[str] = []
    if not snapshot.get("host_version") or snapshot.get("host_version") == "unsupported":
        unsupported.append("host_version")
    if not isinstance(snapshot.get("capability_fingerprint"), str) or not re.fullmatch(
        r"[0-9a-f]{64}", str(snapshot.get("capability_fingerprint"))
    ):
        unsupported.append("capability_fingerprint")
    presentation = snapshot.get("presentation", {})
    for key in ("slide_count", "width_emu", "height_emu"):
        if presentation.get(key) == "unsupported":
            unsupported.append(f"presentation.{key}")
    slide_count = presentation.get("slide_count")
    pages = [slide.get("page") for slide in snapshot.get("slides", [])]
    if (
        isinstance(slide_count, bool)
        or not isinstance(slide_count, int)
        or slide_count < 1
        or pages != list(range(1, slide_count + 1))
    ):
        unsupported.append("presentation.page_coverage")
    for slide in snapshot.get("slides", []):
        if slide.get("slide_id") == "unsupported":
            unsupported.append(f"slide[{slide.get('page')}].slide_id")
        for key in ("width_emu", "height_emu"):
            if slide.get(key) == "unsupported":
                unsupported.append(f"slide[{slide.get('page')}].{key}")
        for shape in slide.get("shapes", []):
            prefix = f"slide[{slide.get('page')}].shape[{shape.get('shape_index')}]"
            for key in ("name", "shape_type", "visible", "z_order"):
                if shape.get(key) == "unsupported":
                    unsupported.append(f"{prefix}.{key}")
            for key, value in (shape.get("geometry") or {}).items():
                if value == "unsupported":
                    unsupported.append(f"{prefix}.geometry.{key}")
            text = shape.get("text")
            if not isinstance(text, Mapping):
                unsupported.append(f"{prefix}.text")
                continue
            if text.get("content") == "unsupported":
                unsupported.append(f"{prefix}.text.content")
            if text.get("runs") == "unsupported":
                unsupported.append(f"{prefix}.text.runs")
            elif isinstance(text.get("runs"), list):
                for run_index, run in enumerate(text["runs"]):
                    for key in ("text", "font_family", "font_size_pt", "bold", "italic", "color_rgb"):
                        if run.get(key) == "unsupported":
                            unsupported.append(f"{prefix}.text.runs[{run_index}].{key}")
            uniform_font = text.get("uniform_font")
            if uniform_font == "unsupported":
                unsupported.append(f"{prefix}.text.uniform_font")
            elif isinstance(uniform_font, Mapping):
                for key, value in uniform_font.items():
                    if value == "unsupported":
                        unsupported.append(f"{prefix}.text.uniform_font.{key}")
            for group_name in ("fill", "line", "picture", "media", "group"):
                value = shape.get(group_name)
                if not isinstance(value, Mapping):
                    unsupported.append(f"{prefix}.{group_name}")
                    continue
                for field in _unsupported_fields(value, f"{prefix}.{group_name}"):
                    unsupported.append(field)
            if shape.get("shape_type") in {11, 13}:
                crop_fraction = (shape.get("picture") or {}).get("crop_fraction")
                if not isinstance(crop_fraction, Mapping):
                    field = f"{prefix}.picture.crop_fraction"
                    if field not in unsupported:
                        unsupported.append(field)
                else:
                    for edge in ("left", "top", "right", "bottom"):
                        value = crop_fraction.get(edge)
                        if (
                            isinstance(value, bool)
                            or not isinstance(value, (int, float))
                            or not math.isfinite(float(value))
                            or not 0 <= float(value) <= 1
                        ):
                            field = f"{prefix}.picture.crop_fraction.{edge}"
                            if field not in unsupported:
                                unsupported.append(field)
            group = shape.get("group") or {}
            if shape.get("shape_type") == 6 and group.get("children_count") == "unsupported":
                unsupported.append(f"{prefix}.group.children_count")
            if group.get("is_child") is True and group.get("parent") == "unsupported":
                unsupported.append(f"{prefix}.group.parent")
    return unsupported


def _validate_real(value: Any, field: str, *, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise AdapterFailure("invalid_patch", f"{field} must be a number.")
    number = float(value)
    if not math.isfinite(number) or not minimum <= number <= maximum:
        raise AdapterFailure("invalid_patch", f"{field} is outside the allowed range.")
    return number


def _normalize_rgb(value: Any, field: str) -> list[int]:
    if isinstance(value, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        return [int(value[index:index + 2], 16) for index in (1, 3, 5)]
    if isinstance(value, Mapping) and set(value) == {"r", "g", "b"}:
        value = [value["r"], value["g"], value["b"]]
    if (
        isinstance(value, list)
        and len(value) == 3
        and all(isinstance(item, int) and not isinstance(item, bool) and 0 <= item <= 255 for item in value)
    ):
        return list(value)
    raise AdapterFailure("invalid_patch", f"{field} must be #RRGGBB, [r,g,b], or {{r,g,b}}.")


def _validate_patch_payload(payload: Mapping[str, Any], source: Path, source_hash: str) -> dict[str, Any]:
    if set(payload) - {"schema_version", "patch_id", "input_sha256", "input_pptx", "input", "write_host", "operations"}:
        raise AdapterFailure("invalid_patch", "Patch contains unknown top-level fields.")
    if payload.get("schema_version") != PATCH_SCHEMA_VERSION:
        raise AdapterFailure("invalid_patch_schema", f"Expected {PATCH_SCHEMA_VERSION}.")
    if "write_host" in payload and payload.get("write_host") != "powerpoint":
        raise AdapterFailure(
            "invalid_write_host",
            "PowerPoint adapter accepts write_host only when it is 'powerpoint'.",
        )

    input_block = payload.get("input_pptx", payload.get("input", {}))
    if input_block is None:
        input_block = {}
    if not isinstance(input_block, Mapping) or set(input_block) - {"sha256", "path"}:
        raise AdapterFailure("invalid_patch", "input_pptx/input must contain only sha256/path.")
    expected_hash = payload.get("input_sha256") or input_block.get("sha256")
    if expected_hash != source_hash:
        raise AdapterFailure(
            "input_hash_mismatch",
            "Patch is not bound to the current source SHA-256.",
            expected=expected_hash,
            actual=source_hash,
        )
    if input_block.get("path") and Path(str(input_block["path"])).resolve() != source:
        raise AdapterFailure("input_path_mismatch", "Patch input path does not match source.")

    operations = payload.get("operations")
    if not isinstance(operations, list) or len(operations) > MAX_OPERATIONS:
        raise AdapterFailure("invalid_patch", f"operations must be a list of at most {MAX_OPERATIONS} items.")

    allowed_fields: dict[str, set[str]] = {
        "set_text": {"op", "page", "target", "expected_before_hash", "text"},
        "set_font": {
            "op", "page", "target", "expected_before_hash", "font_family",
            "font_size_pt", "bold", "italic",
        },
        "set_fill_color": {
            "op", "page", "target", "expected_before_hash", "fill", "line", "text_color", "color",
        },
        "set_position": {"op", "page", "target", "expected_before_hash", "x_pt", "y_pt"},
        "set_size": {"op", "page", "target", "expected_before_hash", "w_pt", "h_pt"},
        "set_rotation": {"op", "page", "target", "expected_before_hash", "rotation_deg"},
        "set_visibility": {"op", "page", "target", "expected_before_hash", "visible"},
        "set_picture_crop": {
            "op", "page", "target", "expected_before_hash", "left", "top", "right", "bottom",
        },
        "set_transparency": {"op", "page", "target", "expected_before_hash", "transparency"},
        "set_z_order": {"op", "page", "target", "expected_before_hash", "z_order"},
        "delete": {"op", "page", "target", "expected_before_hash", "target_kind"},
        "group": {"op", "page", "targets", "expected_before_hash", "name"},
        "ungroup": {"op", "page", "target", "expected_before_hash"},
        "add_textbox": {
            "op", "page", "name", "expected_before_hash", "x_pt", "y_pt", "w_pt", "h_pt", "text", "style",
        },
        "add_shape": {
            "op", "page", "name", "expected_before_hash", "shape_type", "x_pt", "y_pt", "w_pt", "h_pt", "style",
        },
        "add_picture": {
            "op", "page", "name", "expected_before_hash", "asset_path", "x_pt", "y_pt", "w_pt", "h_pt", "crop",
        },
    }
    validated: list[dict[str, Any]] = []
    for index, raw in enumerate(operations):
        if not isinstance(raw, Mapping):
            raise AdapterFailure("invalid_patch", f"Operation {index} must be an object.")
        op = raw.get("op")
        if op not in ALLOWED_OPS:
            raise AdapterFailure("operation_not_allowlisted", f"Operation {op!r} is not allowed.")
        if set(raw) - allowed_fields[op]:
            raise AdapterFailure("invalid_patch", f"Operation {index} contains unknown fields.")
        if op == "delete" and raw.get("target_kind") not in DELETABLE_TARGET_KINDS:
            raise AdapterFailure(
                "invalid_delete_target_kind",
                "delete requires target_kind text_box, basic_shape, or picture.",
                operation=index,
            )
        page = raw.get("page")
        if isinstance(page, bool) or not isinstance(page, int) or page < 1:
            raise AdapterFailure("invalid_patch", f"Operation {index} requires a positive page.")
        expected_before = raw.get("expected_before_hash")
        if op.startswith("add_"):
            if expected_before != "absent":
                raise AdapterFailure("invalid_patch", f"Operation {index} add requires expected_before_hash='absent'.")
            if not isinstance(raw.get("name"), str) or not raw["name"]:
                raise AdapterFailure("invalid_patch", f"Operation {index} add requires a stable name.")
            target: Mapping[str, Any] = {}
        else:
            if not isinstance(expected_before, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_before):
                raise AdapterFailure("invalid_patch", f"Operation {index} needs a full expected_before_hash.")
            if op == "group":
                targets = raw.get("targets")
                if not isinstance(targets, list) or len(targets) < 2:
                    raise AdapterFailure("invalid_patch", f"Operation {index} group requires two targets.")
                for target_item in targets:
                    if not isinstance(target_item, Mapping) or set(target_item) - {"ooxml_id", "name", "fingerprint"}:
                        raise AdapterFailure("invalid_patch", f"Operation {index} has an invalid group target.")
                target = {}
            else:
                target = raw.get("target")
                if not isinstance(target, Mapping) or set(target) - {"ooxml_id", "name", "fingerprint"}:
                    raise AdapterFailure("invalid_patch", f"Operation {index} has an invalid target.")
                if not any(target.get(key) for key in ("ooxml_id", "name", "fingerprint")):
                    raise AdapterFailure("invalid_patch", f"Operation {index} target is empty.")

        normalized_values: dict[str, Any]
        if op == "set_text":
            normalized_values = {"text": raw.get("text")}
        elif op == "set_font":
            normalized_values = {
                key: raw[source_key]
                for key, source_key in (
                    ("name", "font_family"), ("size", "font_size_pt"),
                    ("bold", "bold"), ("italic", "italic"),
                )
                if source_key in raw
            }
        elif op == "set_position":
            normalized_values = {
                key: raw[source_key]
                for key, source_key in (("left", "x_pt"), ("top", "y_pt"))
                if source_key in raw
            }
        elif op == "set_fill_color":
            normalized_values = {key: raw[key] for key in ("fill", "line", "text_color", "color") if key in raw}
        elif op == "set_size":
            normalized_values = {
                key: raw[source_key]
                for key, source_key in (("width", "w_pt"), ("height", "h_pt"))
                if source_key in raw
            }
        elif op == "set_rotation":
            normalized_values = {"rotation": raw.get("rotation_deg")}
        elif op == "set_visibility":
            normalized_values = {"visible": raw.get("visible")}
        elif op == "set_picture_crop":
            normalized_values = {key: raw[key] for key in ("left", "top", "right", "bottom") if key in raw}
        elif op == "set_transparency":
            normalized_values = {"transparency": raw.get("transparency")}
        elif op == "set_z_order":
            normalized_values = {"position": raw.get("z_order")}
        else:
            normalized_values = {}
        validated.append(
            {
                "index": index,
                "op": op,
                "page": page,
                "target": dict(target),
                "expected_before_hash": expected_before,
                "target_kind": raw.get("target_kind") if op == "delete" else None,
                "values": normalized_values,
                "raw": dict(raw),
            }
        )
    return {"operations": validated}


def _load_patch(patch: Mapping[str, Any] | str | os.PathLike[str]) -> Mapping[str, Any]:
    if isinstance(patch, Mapping):
        return patch
    patch_path = Path(patch).resolve()
    if not patch_path.is_file() or patch_path.is_symlink():
        raise AdapterFailure("invalid_patch_path", "Patch must be a regular, non-symlink JSON file.")
    if patch_path.stat().st_size > MAX_PATCH_BYTES:
        raise AdapterFailure("patch_too_large", "Patch exceeds the 512 KiB safety limit.")
    try:
        value = json.loads(patch_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise AdapterFailure("invalid_patch_json", str(exc)) from exc
    if not isinstance(value, Mapping):
        raise AdapterFailure("invalid_patch_json", "Patch root must be an object.")
    return value


def _validate_source(path: str | os.PathLike[str]) -> Path:
    raw = Path(path)
    if raw.is_symlink():
        raise AdapterFailure("source_symlink_denied", "Source PPTX may not be a symlink.")
    source = raw.resolve()
    if not source.is_file() or source.suffix.lower() != ".pptx":
        raise AdapterFailure("invalid_source", "Only an existing .pptx file is accepted.")
    return source


def _validate_phase0_fixture(
    path: str | os.PathLike[str],
    *,
    fixture_kind: str,
) -> Path:
    fixture = _validate_source(path)
    required_name = (
        PHASE0_PRIMARY_FIXTURE_NAME
        if fixture_kind == "primary"
        else PHASE0_GROUP_FIXTURE_NAME
    )
    if fixture.name != required_name:
        raise AdapterFailure(
            "invalid_phase0_fixture_name",
            "Phase 0 accepts only the fixed disposable fixture file name.",
            expected=required_name,
            actual=fixture.name,
        )
    if fixture.stat().st_size > PHASE0_MAX_FIXTURE_BYTES:
        raise AdapterFailure(
            "phase0_fixture_too_large",
            "Phase 0 fixture exceeds the fixed 5 MiB limit.",
        )
    try:
        preflight = preflight_pptx(fixture)
    except CoreError as exc:
        raise AdapterFailure(
            "unsafe_phase0_fixture",
            "Phase 0 fixture failed PPTX security preflight.",
            cause=exc.code,
        ) from exc
    if preflight.get("slide_count") != 1:
        raise AdapterFailure(
            "invalid_phase0_fixture_shape",
            "Phase 0 fixtures must contain exactly one slide.",
        )
    required_shapes = (
        {PHASE0_PRIMARY_SHAPE_NAME}
        if fixture_kind == "primary"
        else {PHASE0_GROUP_SHAPE_NAME, *PHASE0_GROUP_CHILD_NAMES}
    )
    shape_names: set[str] = set()
    group_shape_names: set[str] = set()
    try:
        with zipfile.ZipFile(fixture, "r") as archive:
            slide_root = ET.fromstring(archive.read("ppt/slides/slide1.xml"))
    except (KeyError, OSError, ET.ParseError, zipfile.BadZipFile) as exc:
        raise AdapterFailure(
            "invalid_phase0_fixture_shape",
            "Phase 0 fixture slide structure is unavailable.",
        ) from exc
    for element in slide_root.iter():
        if element.tag.endswith("}cNvPr"):
            name = element.get("name")
            if name:
                shape_names.add(name)
        if element.tag.endswith("}grpSp"):
            for descendant in element.iter():
                if descendant.tag.endswith("}cNvPr") and descendant.get("name"):
                    group_shape_names.add(str(descendant.get("name")))
    if not required_shapes.issubset(shape_names):
        raise AdapterFailure(
            "invalid_phase0_fixture_shape",
            "Phase 0 fixture is missing fixed named objects.",
            missing=sorted(required_shapes - shape_names),
        )
    if fixture_kind == "group" and not {
        PHASE0_GROUP_SHAPE_NAME,
        *PHASE0_GROUP_CHILD_NAMES,
    }.issubset(group_shape_names):
        raise AdapterFailure(
            "invalid_phase0_fixture_group",
            "Group fixture must contain the fixed group and two fixed children.",
        )
    return fixture


def _normalize_phase0_stages(stages: Sequence[str] | None) -> tuple[str, ...]:
    if stages is None:
        return PHASE0_STAGES
    if isinstance(stages, (str, bytes)):
        raise AdapterFailure(
            "invalid_phase0_stage",
            "Phase 0 stages must be a sequence of fixed stage names.",
        )
    normalized = tuple(stages)
    if (
        not normalized
        or any(not isinstance(stage, str) or stage not in PHASE0_STAGE_SET for stage in normalized)
        or len(set(normalized)) != len(normalized)
        or tuple(sorted(normalized, key=PHASE0_STAGES.index)) != normalized
    ):
        raise AdapterFailure(
            "invalid_phase0_stage",
            "Phase 0 stages must be a unique allowlisted subsequence in fixed order.",
            allowed=list(PHASE0_STAGES),
        )
    return normalized


def _phase0_number(value: str, *, positive: bool = False) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise AdapterFailure(
            "invalid_phase0_output",
            "PowerPoint Phase 0 returned a non-numeric fixed field.",
            field_value=str(value)[:100],
        ) from exc
    if not math.isfinite(number) or (positive and number <= 0):
        raise AdapterFailure(
            "invalid_phase0_output",
            "PowerPoint Phase 0 returned an out-of-range fixed field.",
        )
    return number


def _phase0_boolean(value: str) -> None:
    if value.lower() not in {"true", "false"}:
        raise AdapterFailure(
            "invalid_phase0_output",
            "PowerPoint Phase 0 returned an invalid Boolean field.",
        )


def _phase0_rgb(value: str) -> None:
    channels = value.split(",")
    if len(channels) != 3:
        raise AdapterFailure(
            "invalid_phase0_output",
            "PowerPoint Phase 0 returned an invalid RGB field.",
        )
    for channel in channels:
        number = _phase0_number(channel)
        if not number.is_integer() or not 0 <= number <= 255:
            raise AdapterFailure(
                "invalid_phase0_output",
                "PowerPoint Phase 0 returned an out-of-range RGB field.",
            )


def _validate_phase0_response(stage: str, payload: str, staged: Path) -> None:
    """Validate the fixed field shape without interpreting it as approval."""

    if stage == "open":
        if payload != "opened":
            raise AdapterFailure("invalid_phase0_output", "Phase 0 open marker was invalid.")
        return
    if stage == "close":
        if payload != "close_requested":
            raise AdapterFailure("invalid_phase0_output", "Phase 0 close marker was invalid.")
        return

    fields = payload.split("\t")
    if stage == "path":
        if len(fields) != 2 or fields[0] != str(staged):
            raise AdapterFailure(
                "phase0_path_mismatch",
                "PowerPoint did not report the exact private staging path.",
            )
        _phase0_boolean(fields[1])
        return
    if stage == "slide":
        if len(fields) != 3:
            raise AdapterFailure("invalid_phase0_output", "Phase 0 slide fields were invalid.")
        for value in fields:
            number = _phase0_number(value, positive=True)
            if not number.is_integer():
                raise AdapterFailure("invalid_phase0_output", "Phase 0 slide IDs were invalid.")
        return
    if stage == "page_setup":
        if len(fields) != 3:
            raise AdapterFailure("invalid_phase0_output", "Phase 0 page-setup fields were invalid.")
        for value in fields:
            _phase0_number(value, positive=True)
        return
    if stage == "shape":
        if len(fields) != 10 or fields[1] != PHASE0_PRIMARY_SHAPE_NAME:
            raise AdapterFailure("invalid_phase0_output", "Phase 0 shape fields were invalid.")
        count = _phase0_number(fields[0], positive=True)
        shape_type = _phase0_number(fields[2])
        z_order = _phase0_number(fields[9], positive=True)
        if not count.is_integer() or not shape_type.is_integer() or not z_order.is_integer():
            raise AdapterFailure("invalid_phase0_output", "Phase 0 shape integers were invalid.")
        for value in fields[3:8]:
            _phase0_number(value)
        _phase0_boolean(fields[8])
        return
    if stage == "text":
        if len(fields) != 7 or not fields[3]:
            raise AdapterFailure("invalid_phase0_output", "Phase 0 text fields were invalid.")
        _phase0_boolean(fields[0])
        _phase0_boolean(fields[1])
        _phase0_number(fields[4], positive=True)
        _phase0_boolean(fields[5])
        _phase0_boolean(fields[6])
        return
    if stage == "run":
        if not fields:
            raise AdapterFailure("invalid_phase0_output", "Phase 0 run fields were invalid.")
        count = _phase0_number(fields[0])
        if not count.is_integer() or not 0 <= count <= 256:
            raise AdapterFailure("invalid_phase0_output", "Phase 0 run count was invalid.")
        return
    if stage == "fill":
        if len(fields) != 4:
            raise AdapterFailure("invalid_phase0_output", "Phase 0 fill fields were invalid.")
        _phase0_boolean(fields[0])
        if not fields[1]:
            raise AdapterFailure("invalid_phase0_output", "Phase 0 fill type was empty.")
        _phase0_rgb(fields[2])
        _phase0_number(fields[3])
        return
    if stage == "line":
        if len(fields) != 3:
            raise AdapterFailure("invalid_phase0_output", "Phase 0 line fields were invalid.")
        _phase0_rgb(fields[0])
        _phase0_number(fields[1])
        _phase0_number(fields[2])
        return
    if stage == "group":
        if len(fields) != 3:
            raise AdapterFailure("invalid_phase0_output", "Phase 0 group fields were invalid.")
        shape_type = _phase0_number(fields[0])
        count = _phase0_number(fields[1], positive=True)
        children = set(filter(None, fields[2].split(",")))
        if (
            not shape_type.is_integer()
            or not count.is_integer()
            or count != len(PHASE0_GROUP_CHILD_NAMES)
            or children != set(PHASE0_GROUP_CHILD_NAMES)
        ):
            raise AdapterFailure("invalid_phase0_output", "Phase 0 group fields were invalid.")
        return
    raise AdapterFailure("invalid_phase0_stage", "Unknown Phase 0 stage.")


def _validate_run_root(path: str | os.PathLike[str]) -> Path:
    run_root = Path(path).resolve()
    if run_root in {Path("/"), Path.home().resolve()}:
        raise AdapterFailure("unsafe_run_root", "A broad filesystem root is not allowed.")
    run_root.mkdir(parents=True, exist_ok=True)
    return run_root


def _validate_cleanup_staged_path(
    path: str | os.PathLike[str],
    *,
    home: Path,
) -> Path:
    raw_text = os.fspath(path)
    raw = Path(raw_text)
    if not raw.is_absolute() or os.path.normpath(raw_text) != raw_text:
        raise AdapterFailure(
            "unsafe_cleanup_path",
            "Cleanup requires an absolute normalized staging path.",
        )
    container_root = home / CONTAINER_RELATIVE
    candidate = Path(raw_text)
    try:
        relative = candidate.relative_to(container_root)
    except ValueError as exc:
        raise AdapterFailure(
            "unsafe_cleanup_path",
            "Cleanup path is outside the PowerPoint private staging root.",
        ) from exc
    if (
        len(relative.parts) != 2
        or not re.fullmatch(r"session-[0-9a-f]{32}", relative.parts[0])
        or not relative.parts[1].lower().endswith(".pptx")
    ):
        raise AdapterFailure(
            "unsafe_cleanup_path",
            "Cleanup path must identify one PPTX directly inside a generated session directory.",
        )

    session_dir = container_root / relative.parts[0]
    for existing, expected_kind in ((session_dir, "directory"), (candidate, "file")):
        try:
            info = os.lstat(existing)
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise AdapterFailure(
                "unsafe_cleanup_path",
                "Cleanup staging identity could not be inspected safely.",
                path=str(existing),
                errno=exc.errno,
            ) from exc
        if stat.S_ISLNK(info.st_mode) or info.st_uid != os.getuid():
            raise AdapterFailure(
                "unsafe_cleanup_path",
                "Cleanup staging path contains a symlink or foreign-owned object.",
                path=str(existing),
            )
        if expected_kind == "directory" and not stat.S_ISDIR(info.st_mode):
            raise AdapterFailure(
                "unsafe_cleanup_path",
                "Cleanup session component is not a directory.",
                path=str(existing),
            )
        if expected_kind == "file" and not stat.S_ISREG(info.st_mode):
            raise AdapterFailure(
                "unsafe_cleanup_path",
                "Cleanup target is not a regular file.",
                path=str(existing),
            )
    return candidate


def _copy_exclusive(
    source: Path,
    destination: Path,
    *,
    expected: FileFingerprint | None = None,
) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_info = os.lstat(source)
    if stat.S_ISLNK(source_info.st_mode) or not stat.S_ISREG(source_info.st_mode):
        raise AdapterFailure("source_symlink_denied", "Source changed into a symlink or non-regular file.")
    expected_identity = (
        source_info.st_dev,
        source_info.st_ino,
        source_info.st_size,
        source_info.st_mtime_ns,
        source_info.st_ctime_ns,
    )
    source_fd: int | None = None
    destination_fd: int | None = None
    created = False
    digest = hashlib.sha256()
    try:
        source_fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        opened = os.fstat(source_fd)
        opened_identity = (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        )
        if opened_identity != expected_identity:
            raise AdapterFailure("source_changed", "Source changed before staging copy.")
        destination_fd = os.open(
            destination,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        created = True
        while True:
            chunk = os.read(source_fd, 1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            view = memoryview(chunk)
            while view:
                written = os.write(destination_fd, view)
                view = view[written:]
        os.fsync(destination_fd)
        final = os.fstat(source_fd)
        path_after = os.lstat(source)
        final_identity = (
            final.st_dev,
            final.st_ino,
            final.st_size,
            final.st_mtime_ns,
            final.st_ctime_ns,
        )
        path_identity = (
            path_after.st_dev,
            path_after.st_ino,
            path_after.st_size,
            path_after.st_mtime_ns,
            path_after.st_ctime_ns,
        )
        copied = FileFingerprint(
            digest.hexdigest(),
            final.st_size,
            final.st_mtime_ns,
            final.st_dev,
            final.st_ino,
            final.st_ctime_ns,
        )
        if (
            final_identity != expected_identity
            or path_identity != expected_identity
            or stat.S_ISLNK(path_after.st_mode)
            or not stat.S_ISREG(path_after.st_mode)
            or (expected is not None and copied != expected)
        ):
            raise AdapterFailure("source_changed", "Source changed before or during staging copy.")
    except FileExistsError as exc:
        raise AdapterFailure("staging_collision", "PowerPoint staging destination already exists.") from exc
    except OSError as exc:
        raise AdapterFailure("staging_copy_failed", f"Secure staging copy failed: {exc}") from exc
    except Exception:
        if created:
            try:
                destination.unlink()
            except OSError:
                pass
        raise
    finally:
        if destination_fd is not None:
            os.close(destination_fd)
        if source_fd is not None:
            os.close(source_fd)


def _work_output_path(source: Path, run_root: Path, output_hash: str) -> Path:
    current = run_root
    for component in (".gorden-incremental", "work", "powerpoint"):
        candidate = current / component
        try:
            os.mkdir(candidate, 0o700)
        except FileExistsError:
            pass
        info = os.lstat(candidate)
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
            raise AdapterFailure(
                "unsafe_work_directory",
                "PowerPoint work path contains a symlink or non-directory.",
                path=str(candidate),
            )
        if info.st_uid != os.getuid():
            raise AdapterFailure(
                "unsafe_work_directory_owner",
                "PowerPoint work path is not owned by the current user.",
                path=str(candidate),
            )
        current = candidate
    work_dir = current
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    return work_dir / (
        f"{source.stem}__powerpoint-work-{stamp}-{output_hash[:8]}-{uuid.uuid4().hex}.pptx"
    )


def _native_preview_path(run_root: Path, pptx_hash: str) -> Path:
    current = run_root
    for component in (".gorden-incremental", "native", "powerpoint"):
        candidate = current / component
        try:
            os.mkdir(candidate, 0o700)
        except FileExistsError:
            pass
        info = os.lstat(candidate)
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
            raise AdapterFailure(
                "unsafe_native_directory",
                "PowerPoint native evidence path contains a symlink or non-directory.",
                path=str(candidate),
            )
        if info.st_uid != os.getuid():
            raise AdapterFailure(
                "unsafe_native_directory_owner",
                "PowerPoint native evidence path is not owned by the current user.",
                path=str(candidate),
            )
        current = candidate
    return current / f"preview-{pptx_hash[:8]}-{uuid.uuid4().hex}.pdf"


def _copy_exclusive_managed_output(source: Path, destination: Path) -> None:
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    directory_fd = os.open(destination.parent, flags)
    source_fd: int | None = None
    try:
        directory_info = os.fstat(directory_fd)
        if not stat.S_ISDIR(directory_info.st_mode) or directory_info.st_uid != os.getuid():
            raise AdapterFailure(
                "unsafe_managed_output_directory",
                "Managed output directory changed before publication.",
                path=str(destination.parent),
            )
        source_flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        source_fd = os.open(source, source_flags)
        source_info = os.fstat(source_fd)
        if not stat.S_ISREG(source_info.st_mode):
            raise AdapterFailure(
                "unsafe_managed_output_source",
                "Managed output source must be a regular non-symlink file.",
                path=str(source),
            )
        output_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        output_fd = os.open(destination.name, output_flags, 0o600, dir_fd=directory_fd)
        try:
            with (
                os.fdopen(source_fd, "rb", closefd=False) as src,
                os.fdopen(output_fd, "wb", closefd=False) as dst,
            ):
                shutil.copyfileobj(src, dst, length=1024 * 1024)
                dst.flush()
                os.fsync(dst.fileno())
        finally:
            os.close(output_fd)
    finally:
        if source_fd is not None:
            os.close(source_fd)
        os.close(directory_fd)


def _resolve_target(snapshot: Mapping[str, Any], operation: Mapping[str, Any]) -> Mapping[str, Any]:
    page = operation["page"]
    slides = [slide for slide in snapshot.get("slides", []) if slide.get("page") == page]
    if len(slides) != 1:
        raise AdapterFailure("slide_not_found", f"Slide {page} is not uniquely available.")
    shapes = list(slides[0].get("shapes", []))
    target = operation["target"]
    if target.get("ooxml_id") and not target.get("name") and not target.get("fingerprint"):
        raise AdapterFailure(
            "ooxml_id_unsupported",
            "PowerPoint AppleScript does not expose OOXML shape IDs; provide name/fingerprint.",
        )
    if target.get("name"):
        shapes = [shape for shape in shapes if shape.get("name") == target["name"]]
    if target.get("fingerprint"):
        shapes = [shape for shape in shapes if shape.get("fingerprint") == target["fingerprint"]]
    if len(shapes) != 1:
        raise AdapterFailure(
            "ambiguous_target",
            "Target selector did not resolve to exactly one existing shape.",
            page=page,
            matches=len(shapes),
        )
    shape = shapes[0]
    if shape.get("fingerprint") != operation["expected_before_hash"]:
        raise AdapterFailure(
            "expected_before_hash_mismatch",
            "Shape changed after the patch was authored.",
            page=page,
            shape=shape.get("name"),
            expected=operation["expected_before_hash"],
            actual=shape.get("fingerprint"),
        )
    return shape


def _validate_delete_target_kind(
    operation: Mapping[str, Any], shape: Mapping[str, Any]
) -> None:
    if operation.get("op") != "delete":
        return
    shape_type = shape.get("shape_type")
    actual_kind = (
        DELETE_TARGET_KIND_BY_SHAPE_TYPE.get(shape_type)
        if isinstance(shape_type, int) and not isinstance(shape_type, bool)
        else None
    )
    if actual_kind is None:
        raise AdapterFailure(
            "delete_shape_type_denied",
            "PowerPoint delete is limited to text boxes, basic shapes, and pictures.",
            shape_type=shape_type,
        )
    declared_kind = operation.get("target_kind")
    if declared_kind != actual_kind:
        raise AdapterFailure(
            "delete_target_kind_mismatch",
            "delete target_kind does not match the resolved PowerPoint shape type.",
            declared=declared_kind,
            actual=actual_kind,
            shape_type=shape_type,
        )


def _operation_args(operation: Mapping[str, Any], shape: Mapping[str, Any]) -> list[str]:
    op = operation["op"]
    values = operation["values"]
    host_op = {
        "set_position": "set_geometry",
        "set_size": "set_geometry",
        "set_rotation": "set_geometry",
        "set_picture_crop": "set_crop",
        "delete": "delete_shape",
    }.get(op, op)
    allowed_values: dict[str, set[str]] = {
        "set_text": {"text"},
        "set_position": {"left", "top"},
        "set_size": {"width", "height"},
        "set_rotation": {"rotation"},
        "set_font": {"name", "size", "bold", "italic", "color"},
        "set_fill_color": {"fill", "line", "text_color", "color"},
        "set_visibility": {"visible"},
        "set_picture_crop": {"left", "top", "right", "bottom"},
        "set_transparency": {"transparency"},
        "set_z_order": {"position"},
        "delete": set(),
    }
    unknown = set(values) - allowed_values[op]
    if unknown:
        raise AdapterFailure("invalid_patch", f"{op} contains unknown values: {sorted(unknown)}")
    prefix = [str(operation["page"]), str(shape["name"]), str(host_op)]

    if op == "set_text":
        text = values.get("text")
        if not isinstance(text, str) or "\x00" in text or len(text) > MAX_TEXT_LENGTH:
            raise AdapterFailure("invalid_patch", "set_text requires safe text up to 100,000 characters.")
        return prefix + [text]
    if op in {"set_position", "set_size", "set_rotation"}:
        if not values:
            raise AdapterFailure("invalid_patch", f"{op} must change at least one field.")
        output: list[str] = []
        for field in ("left", "top", "width", "height", "rotation"):
            if field not in values:
                output.append("__KEEP__")
                continue
            minimum = 0.001 if field in {"width", "height"} else -100_000.0
            maximum = 100_000.0 if field != "rotation" else 36_000.0
            output.append(str(_validate_real(values[field], field, minimum=minimum, maximum=maximum)))
        return prefix + output
    if op == "set_font":
        if not values:
            raise AdapterFailure("invalid_patch", "set_font must change at least one field.")
        name = values.get("name", "__KEEP__")
        if name != "__KEEP__" and (
            not isinstance(name, str) or not name.strip() or "\x00" in name or len(name) > 256
        ):
            raise AdapterFailure("invalid_patch", "Invalid font name.")
        size = "__KEEP__" if "size" not in values else str(
            _validate_real(values["size"], "size", minimum=0.1, maximum=1000.0)
        )
        bool_args: list[str] = []
        for key in ("bold", "italic"):
            if key not in values:
                bool_args.append("__KEEP__")
            elif isinstance(values[key], bool):
                bool_args.append(str(values[key]).lower())
            else:
                raise AdapterFailure("invalid_patch", f"{key} must be boolean.")
        color = values.get("color")
        if color is None:
            colors = ["__KEEP__", "__KEEP__", "__KEEP__"]
        elif (
            isinstance(color, list)
            and len(color) == 3
            and all(isinstance(item, int) and not isinstance(item, bool) and 0 <= item <= 255 for item in color)
        ):
            colors = [str(item) for item in color]
        else:
            raise AdapterFailure("invalid_patch", "color must be [r,g,b] integers.")
        return prefix + [str(name), size, *bool_args, *colors]
    if op == "set_fill_color":
        selected = [(key, values[key]) for key in ("fill", "line", "text_color", "color") if key in values]
        if len(selected) != 1:
            raise AdapterFailure("invalid_patch", "set_fill_color must set exactly one fill, line, or text color.")
        key, raw_color = selected[0]
        channel = {"fill": "fill", "color": "fill", "line": "line", "text_color": "text"}[key]
        color = _normalize_rgb(raw_color, key)
        return prefix + [channel, *[str(item) for item in color]]
    if op == "set_visibility":
        if set(values) != {"visible"} or not isinstance(values["visible"], bool):
            raise AdapterFailure("invalid_patch", "set_visibility requires one boolean visible value.")
        return prefix + [str(values["visible"]).lower()]
    if op == "set_picture_crop":
        if not values:
            raise AdapterFailure("invalid_patch", "set_crop must change at least one edge.")
        return prefix + [
            "__KEEP__" if key not in values else str(
                _validate_real(values[key], key, minimum=-100_000.0, maximum=100_000.0)
            )
            for key in ("left", "top", "right", "bottom")
        ]
    if op == "set_transparency":
        if set(values) != {"transparency"}:
            raise AdapterFailure("invalid_patch", "set_transparency requires one value.")
        return prefix + [str(_validate_real(values["transparency"], "transparency", minimum=0, maximum=100))]
    if op == "set_z_order":
        if set(values) != {"position"} or values["position"] not in Z_ORDER_VALUES:
            raise AdapterFailure("invalid_patch", f"position must be one of {sorted(Z_ORDER_VALUES)}.")
        return prefix + [str(values["position"])]
    if op == "delete":
        if values:
            raise AdapterFailure("invalid_patch", "delete_shape accepts no values.")
        return prefix
    raise AdapterFailure("operation_not_allowlisted", f"Operation {op!r} is not executable by AppleScript.")


class PowerPointAdapter:
    def __init__(
        self,
        *,
        runner: Runner | Callable[..., Any] | None = None,
        app_path: str | os.PathLike[str] | None = None,
        home: str | os.PathLike[str] | None = None,
        process_probe: Callable[[], bool] | None = None,
        file_handle_probe: Callable[[Path], bool] | None = None,
        sleep_fn: Callable[[float], None] | None = None,
        static_command: Callable[..., tuple[int, str, str]] | None = None,
        approved_capability_fingerprint: str | None = None,
    ) -> None:
        self.runner = runner or OsaScriptRunner()
        self.app_path = Path(app_path) if app_path else DEFAULT_APP_PATH
        self.home = Path(home).resolve() if home else Path.home().resolve()
        self.process_probe = process_probe or _default_process_probe
        self.file_handle_probe = file_handle_probe or _default_file_handle_probe
        self.sleep_fn = sleep_fn or time.sleep
        self.static_command = static_command or _command_output
        self.approved_capability_fingerprint = approved_capability_fingerprint

    def _static_output(
        self, argv: Sequence[str], timeout: int = 10
    ) -> tuple[int, str, str]:
        try:
            return self.static_command(list(argv), timeout=timeout)
        except TypeError:
            return self.static_command(list(argv), timeout)

    def doctor(self) -> dict[str, Any]:
        """Perform static compatibility checks without sending an AppleEvent."""

        blockers: list[dict[str, Any]] = []
        info_plist = self.app_path / "Contents/Info.plist"
        executable = self.app_path / "Contents/MacOS/Microsoft PowerPoint"
        sdef = self.app_path / "Contents/Resources/PowerPoint.sdef"
        metadata: dict[str, Any] = {}

        if not self.app_path.is_dir():
            blockers.append(_blocker("powerpoint_not_installed", "Microsoft PowerPoint.app was not found."))
        if info_plist.is_file():
            try:
                with info_plist.open("rb") as handle:
                    metadata = plistlib.load(handle)
            except (OSError, plistlib.InvalidFileException) as exc:
                blockers.append(_blocker("invalid_info_plist", str(exc)))
        else:
            blockers.append(_blocker("missing_info_plist", "PowerPoint Info.plist is missing."))

        bundle_id = metadata.get("CFBundleIdentifier")
        if bundle_id != POWERPOINT_BUNDLE_ID:
            blockers.append(_blocker("unexpected_bundle_id", f"Unexpected bundle id {bundle_id}."))
        version = metadata.get("CFBundleShortVersionString")
        build = metadata.get("CFBundleVersion")
        if not isinstance(version, str) or not version.strip():
            blockers.append(_blocker("missing_version", "PowerPoint version is unavailable."))
            version = None
        if not isinstance(build, str) or not build.strip():
            blockers.append(_blocker("missing_build", "PowerPoint build is unavailable."))
            build = None

        architectures: list[str] = []
        executable_hash: str | None = None
        if executable.is_file():
            executable_hash = _sha256(executable)
            return_code, stdout, _ = self._static_output(["/usr/bin/lipo", "-archs", str(executable)])
            if return_code == 0:
                architectures = sorted(set(stdout.strip().split()))
            else:
                blockers.append(_blocker("architecture_probe_failed", "PowerPoint architectures could not be read."))
            if "arm64" not in architectures:
                blockers.append(_blocker("arm64_missing", "PowerPoint does not advertise an arm64 executable slice."))
        else:
            blockers.append(_blocker("missing_executable", "PowerPoint executable is missing."))

        sdef_hash = None
        missing_terms: list[str] = []
        if sdef.is_file():
            sdef_hash = _sha256(sdef)
            try:
                missing_terms = _sdef_capability_gaps(sdef)
            except AdapterFailure as exc:
                blockers.append(_blocker(exc.code, exc.message, **exc.details))
            if missing_terms:
                blockers.append(
                    _blocker(
                        "sdef_terms_missing",
                        "Required class-scoped AppleScript terms are absent.",
                        terms=missing_terms,
                    )
                )
        else:
            blockers.append(_blocker("sdef_missing", "PowerPoint.sdef is missing."))

        verify_returncode, _, verify_stderr = self._static_output(
            ["/usr/bin/codesign", "--verify", "--strict", str(self.app_path)]
        )
        if verify_returncode != 0:
            blockers.append(
                _blocker(
                    "code_signature_invalid",
                    "PowerPoint failed codesign --verify --strict.",
                    stderr=verify_stderr[-1000:],
                )
            )
        details_returncode, codesign_stdout, codesign_stderr = self._static_output(
            ["/usr/bin/codesign", "-dv", "--verbose=4", str(self.app_path)]
        )
        if details_returncode != 0:
            blockers.append(_blocker("signature_details_unavailable", "PowerPoint signing details are unavailable."))
        codesign_text = codesign_stderr + "\n" + codesign_stdout
        team_match = re.search(r"^TeamIdentifier=(.+)$", codesign_text, re.MULTILINE)
        team_identifier = team_match.group(1).strip() if team_match else None
        if team_identifier != EXPECTED_TEAM_ID:
            blockers.append(
                _blocker(
                    "unexpected_team_identifier",
                    "PowerPoint signing team does not match the allowlist.",
                    expected=EXPECTED_TEAM_ID,
                    actual=team_identifier,
                )
            )
        template_hashes = {
            "inventory": hashlib.sha256(INVENTORY_SCRIPT.encode("utf-8")).hexdigest(),
            "snapshot": hashlib.sha256(SNAPSHOT_SCRIPT.encode("utf-8")).hexdigest(),
            "group_flatten": hashlib.sha256(GROUP_FLATTEN_FOR_SNAPSHOT_SCRIPT.encode("utf-8")).hexdigest(),
            "apply": hashlib.sha256(APPLY_OPERATION_SCRIPT.encode("utf-8")).hexdigest(),
            "render": hashlib.sha256(RENDER_PDF_SCRIPT.encode("utf-8")).hexdigest(),
            "cleanup": hashlib.sha256(CLEANUP_STAGED_PRESENTATION_SCRIPT.encode("utf-8")).hexdigest(),
            "cleanup_verify": hashlib.sha256(VERIFY_STAGED_PRESENTATION_CLOSED_SCRIPT.encode("utf-8")).hexdigest(),
            "phase0_probe": hashlib.sha256(PHASE0_PROBE_SCRIPT.encode("utf-8")).hexdigest(),
        }
        try:
            parser_compiler_identity = _parser_compiler_identity()
        except OSError as exc:
            parser_compiler_identity = {
                "id": PARSER_COMPILER_ID,
                "adapter_source_sha256": None,
            }
            blockers.append(
                _blocker(
                    "adapter_source_unreadable",
                    "PowerPoint adapter source could not be hashed.",
                    error=str(exc),
                )
            )
        fingerprint_payload = {
            "bundle_id": bundle_id,
            "version": version,
            "build": build,
            "architectures": architectures,
            "executable_sha256": executable_hash,
            "sdef_sha256": sdef_hash,
            "team_identifier": team_identifier,
            "template_hashes": template_hashes,
            "parser_compiler_identity": parser_compiler_identity,
        }
        capability_fingerprint = hashlib.sha256(
            json.dumps(fingerprint_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        if (
            self.approved_capability_fingerprint is not None
            and capability_fingerprint != self.approved_capability_fingerprint
        ):
            blockers.append(
                _blocker(
                    "capability_fingerprint_mismatch",
                    "PowerPoint capability fingerprint differs from the approved value.",
                    expected=self.approved_capability_fingerprint,
                    actual=capability_fingerprint,
                )
            )

        return {
            "schema_version": "powerpoint-doctor.v1",
            "host": "powerpoint",
            "backend_id": BACKEND_ID,
            "status": "ready" if not blockers else "blocked",
            # Static identity readiness is deliberately separate from live,
            # fixture-backed capability approval.  The controller must keep
            # production operations fail closed until a bound Phase 0 evidence
            # digest is explicitly approved and surfaced here.
            "runtime_ready": False,
            "functional_capabilities_verified": False,
            "functional_evidence_sha256": None,
            "functional_evidence_schema_version": None,
            "functional_evidence_suite_id": None,
            "checked_at": _utc_now(),
            "probe_kind": "static",
            "apple_events_sent": False,
            "app_path": str(self.app_path),
            "bundle_id": bundle_id,
            "version": version,
            "host_version": version,
            "build": build,
            "architectures": architectures,
            "executable_sha256": executable_hash,
            "sdef_path": str(sdef),
            "sdef_sha256": sdef_hash,
            "team_identifier": team_identifier,
            "codesign_strict_verified": verify_returncode == 0,
            "adapter_source_sha256": parser_compiler_identity.get("adapter_source_sha256"),
            "parser_compiler_identity": parser_compiler_identity,
            "capability_fingerprint": capability_fingerprint,
            "process_running": self.process_probe(),
            "capabilities": {
                "fixed_applescript_existing_shape_ops": sorted(APPLE_SCRIPT_OPS),
                "native_snapshot": True,
                "pdf_preview": True,
                "requires_uninstalled_ppam": sorted(VBA_REQUIRED_OPS),
            },
            "blockers": blockers,
        }

    def _host_gate(self) -> dict[str, Any]:
        identity = self.doctor()
        fingerprint = identity.get("capability_fingerprint")
        if identity.get("status") != "ready":
            raise AdapterFailure(
                "host_identity_untrusted",
                "PowerPoint static identity/capability gate did not pass.",
                blockers=identity.get("blockers", []),
            )
        if not isinstance(fingerprint, str) or not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
            raise AdapterFailure(
                "capability_fingerprint_missing",
                "PowerPoint capability fingerprint is unavailable.",
            )
        return identity

    def _production_host_gate(self) -> dict[str, Any]:
        """Require explicit fixture-backed approval for production host actions."""

        identity = self._host_gate()
        evidence_sha256 = identity.get("functional_evidence_sha256")
        evidence_schema = identity.get("functional_evidence_schema_version")
        evidence_suite = identity.get("functional_evidence_suite_id")
        if (
            identity.get("backend_id") != BACKEND_ID
            or identity.get("runtime_ready") is not True
            or identity.get("functional_capabilities_verified") is not True
            or not isinstance(evidence_sha256, str)
            or re.fullmatch(r"[0-9a-f]{64}", evidence_sha256) is None
            or not isinstance(evidence_schema, str)
            or not evidence_schema.strip()
            or not isinstance(evidence_suite, str)
            or not evidence_suite.strip()
        ):
            raise AdapterFailure(
                "functional_capability_unverified",
                "PowerPoint production automation remains locked until bound Phase 0 evidence is approved.",
            )
        return identity

    def _assert_host_unchanged(self, baseline: Mapping[str, Any]) -> dict[str, Any]:
        functional_baseline = (
            baseline.get("runtime_ready") is True
            and baseline.get("functional_capabilities_verified") is True
        )
        current = (
            self._production_host_gate() if functional_baseline else self._host_gate()
        )
        compared_fields = ["backend_id", "capability_fingerprint", "host_version"]
        if functional_baseline:
            compared_fields.extend(
                [
                    "runtime_ready",
                    "functional_capabilities_verified",
                    "functional_evidence_sha256",
                    "functional_evidence_schema_version",
                    "functional_evidence_suite_id",
                ]
            )
        changed_fields = [
            field for field in compared_fields
            if current.get(field) != baseline.get(field)
        ]
        if changed_fields:
            raise AdapterFailure(
                "host_capability_changed_during_operation",
                "PowerPoint host or functional evidence changed during the active operation.",
                changed_fields=changed_fields,
                before={field: baseline.get(field) for field in changed_fields},
                after={field: current.get(field) for field in changed_fields},
            )
        return current

    def _guard_user_session(
        self,
        *,
        known_paths: Sequence[Path] = (),
        allow_running: bool = False,
    ) -> list[dict[str, Any]]:
        if not self.process_probe():
            return []
        try:
            inventory = _parse_inventory(_invoke_runner(self.runner, INVENTORY_SCRIPT, []))
        except AdapterFailure as exc:
            raise AdapterFailure(
                "running_state_unverifiable",
                "PowerPoint is running and its open presentations could not be safely inventoried.",
                cause=exc.code,
            ) from exc
        known = {str(path.resolve()) for path in known_paths}
        unsaved = [doc for doc in inventory if not doc["saved"] or not doc["full_path"]]
        unknown = [doc for doc in inventory if doc["full_path"] not in known]
        if unsaved:
            raise AdapterFailure(
                "unsaved_presentations_open",
                "PowerPoint has unsaved presentations; automation is blocked.",
                count=len(unsaved),
            )
        if unknown and not allow_running:
            raise AdapterFailure(
                "unknown_presentations_open",
                "PowerPoint has user presentations open; automation is blocked by default.",
                count=len(unknown),
                paths=[doc["full_path"] for doc in unknown],
            )
        return inventory

    def cleanup_staged_presentation(
        self,
        staged_path: str | os.PathLike[str],
        *,
        close_already_requested: bool = False,
    ) -> dict[str, Any]:
        """Close only one exact adapter-owned staging presentation without saving.

        The target file may already have been removed after an older failed run;
        lexical containment and the generated session name remain mandatory.
        Other open presentations are deliberately neither inventoried nor touched.
        """

        cleanup_attempted = False
        try:
            staged = _validate_cleanup_staged_path(staged_path, home=self.home)
            if not self.process_probe():
                return {
                    "schema_version": "powerpoint-cleanup.v1",
                    "host": "powerpoint",
                    "status": "not_running",
                    "staged_path": str(staged),
                    "cleanup_attempted": False,
                }
            host_identity = self._host_gate()
            cleanup_attempted = True
            close_requested = False
            status_value: str | None = None
            if close_already_requested:
                close_requested = True
            else:
                response = _invoke_runner(
                    self.runner,
                    CLEANUP_STAGED_PRESENTATION_SCRIPT,
                    [str(staged)],
                    timeout=int(CLEANUP_OSASCRIPT_TIMEOUT_SECONDS),
                ).strip()
                if response == "NOT_OPEN":
                    status_value = "not_open"
                elif response == "CLOSED":  # compatibility with audited test runners
                    status_value = "closed"
                elif response == "CLOSE_REQUESTED":
                    close_requested = True
                else:
                    raise AdapterFailure(
                        "unexpected_cleanup_response",
                        "PowerPoint did not return a recognized exact-path cleanup result.",
                        response=response[:200],
                    )
            release_started = time.monotonic()
            release_attempts = 0
            os_release_observed = status_value is not None
            lock_path = staged.with_name(f"~${staged.name}")
            if close_requested:
                deadline = release_started + CLEANUP_RELEASE_TIMEOUT_SECONDS
                while True:
                    release_attempts += 1
                    staged_handle_open = self.file_handle_probe(staged)
                    lock_handle_open = self.file_handle_probe(lock_path)
                    lock_exists = lock_path.exists()
                    if not staged_handle_open and not lock_handle_open and not lock_exists:
                        os_release_observed = True
                        break
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    self.sleep_fn(min(CLEANUP_RELEASE_POLL_SECONDS, remaining))
                if os_release_observed:
                    response = _invoke_runner(
                        self.runner,
                        VERIFY_STAGED_PRESENTATION_CLOSED_SCRIPT,
                        [str(staged)],
                        timeout=int(CLEANUP_OSASCRIPT_TIMEOUT_SECONDS),
                    ).strip()
                    if response == "NOT_OPEN":
                        status_value = "closed"
                    elif response != "STILL_OPEN":
                        raise AdapterFailure(
                            "unexpected_cleanup_verification_response",
                            "PowerPoint returned an unexpected exact-path verification result.",
                            response=response[:200],
                        )
            if status_value is None:
                raise AdapterFailure(
                    "cleanup_close_verification_failed",
                    "PowerPoint retained the exact staged presentation after one fixed close request.",
                    os_release_observed=os_release_observed,
                    release_attempts=release_attempts,
                    release_wait_ms=int(round((time.monotonic() - release_started) * 1000)),
                    lock_path=str(lock_path),
                )
            self._assert_host_unchanged(host_identity)
            return {
                "schema_version": "powerpoint-cleanup.v1",
                "host": "powerpoint",
                "status": status_value,
                "staged_path": str(staged),
                "cleanup_attempted": cleanup_attempted,
                "close_request_count": 1 if close_requested else 0,
                "os_release_observed": os_release_observed,
                "release_attempts": release_attempts,
                "release_wait_ms": int(round((time.monotonic() - release_started) * 1000)),
                "host_version": host_identity["host_version"],
                "capability_fingerprint": host_identity["capability_fingerprint"],
            }
        except AdapterFailure as exc:
            return {
                **_blocked(exc.code, exc.message, **exc.details),
                "schema_version": "powerpoint-cleanup.v1",
                "staged_path": os.fspath(staged_path),
                "cleanup_attempted": cleanup_attempted,
            }

    def _finalize_staged_session(
        self,
        session_dir: Path | None,
        staged: Path | None,
    ) -> dict[str, Any] | None:
        if session_dir is None or staged is None:
            return None
        cleanup = dict(self.cleanup_staged_presentation(staged))
        if cleanup.get("status") == "blocked":
            cleanup["session_removed"] = False
            cleanup["session_retained_path"] = str(session_dir)
            return cleanup
        try:
            if session_dir.exists():
                shutil.rmtree(session_dir)
        except OSError as exc:
            return {
                **_blocked(
                    "staged_session_remove_failed",
                    "The closed private PowerPoint session directory could not be removed.",
                    path=str(session_dir),
                    errno=exc.errno,
                ),
                "schema_version": "powerpoint-cleanup.v1",
                "staged_path": str(staged),
                "cleanup_attempted": cleanup.get("cleanup_attempted", False),
                "close_result": cleanup,
                "session_removed": False,
                "session_retained_path": str(session_dir),
            }
        cleanup["session_removed"] = True
        return cleanup

    def _remove_closed_staged_session(
        self,
        session_dir: Path,
        staged: Path,
        cleanup: Mapping[str, Any],
    ) -> dict[str, Any]:
        output = dict(cleanup)
        try:
            if session_dir.exists():
                shutil.rmtree(session_dir)
        except OSError as exc:
            return {
                **_blocked(
                    "staged_session_remove_failed",
                    "The closed private PowerPoint Phase 0 session could not be removed.",
                    path=str(session_dir),
                    errno=exc.errno,
                ),
                "schema_version": "powerpoint-cleanup.v1",
                "staged_path": str(staged),
                "cleanup_attempted": cleanup.get("cleanup_attempted", False),
                "close_result": output,
                "session_removed": False,
                "session_retained_path": str(session_dir),
            }
        output["session_removed"] = True
        return output

    def _phase0_stage(
        self,
        fixture: Path,
        *,
        stage: str,
        expected: FileFingerprint,
        host_identity: Mapping[str, Any],
    ) -> dict[str, Any]:
        session_dir: Path | None = None
        staged: Path | None = None
        cleanup: dict[str, Any] | None = None
        started = time.monotonic()
        try:
            session_dir, staged = self._staging_copy(fixture, expected=expected)
            staged_before = _fingerprint(staged)
            output = _invoke_runner(
                self.runner,
                PHASE0_PROBE_SCRIPT,
                [str(staged), stage],
                timeout=int(PHASE0_STAGE_TIMEOUT_SECONDS),
            )
            expected_prefix = f"PHASE0\t{stage}\t"
            if not output.startswith(expected_prefix):
                raise AdapterFailure(
                    "invalid_phase0_output",
                    "PowerPoint Phase 0 returned an unexpected fixed-stage response.",
                )
            response = output[len(expected_prefix):]
            _validate_phase0_response(stage, response, staged)
            marker = {"start": stage, "pass": stage}
            cleanup = dict(
                self.cleanup_staged_presentation(
                    staged,
                    close_already_requested=(stage == "close"),
                )
            )
            if cleanup.get("status") == "blocked":
                raise AdapterFailure(
                    "staged_cleanup_failed",
                    "Phase 0 exact-path cleanup failed.",
                    cleanup=cleanup,
                )
            if not staged.exists():
                raise AdapterFailure(
                    "phase0_staged_copy_missing",
                    "PowerPoint removed the disposable Phase 0 staging copy.",
                )
            staged_after = _fingerprint(staged)
            cleanup = self._remove_closed_staged_session(session_dir, staged, cleanup)
            if cleanup.get("status") == "blocked":
                raise AdapterFailure(
                    "staged_cleanup_failed",
                    "Phase 0 closed staging session could not be removed safely.",
                    cleanup=cleanup,
                )
            self._assert_host_unchanged(host_identity)
            content_or_mtime_save_observed = (
                staged_before.sha256 != staged_after.sha256
                or staged_before.size != staged_after.size
                or staged_before.mtime_ns != staged_after.mtime_ns
            )
            metadata_only_mutation_observed = (
                not content_or_mtime_save_observed
                and staged_before.device == staged_after.device
                and staged_before.inode == staged_after.inode
                and staged_before.ctime_ns != staged_after.ctime_ns
            )
            if content_or_mtime_save_observed or staged_before.device != staged_after.device or staged_before.inode != staged_after.inode:
                raise AdapterFailure(
                    "phase0_staging_changed",
                    "Phase 0 staging changed beyond a permitted ctime-only metadata observation.",
                )
            return {
                "stage": stage,
                "status": "observed",
                "marker": marker,
                "duration_ms": int(round((time.monotonic() - started) * 1000)),
                "response_schema_valid": True,
                "staged_before": _fingerprint_evidence(staged_before),
                "staged_after": _fingerprint_evidence(staged_after),
                "implicit_save_observed": content_or_mtime_save_observed,
                "content_or_mtime_save_observed": content_or_mtime_save_observed,
                "metadata_only_mutation_observed": metadata_only_mutation_observed,
                "cleanup": cleanup,
            }
        except AdapterFailure as exc:
            if session_dir is not None and staged is not None:
                if cleanup is None:
                    cleanup = self._finalize_staged_session(session_dir, staged)
                elif (
                    cleanup.get("status") in {"closed", "not_open", "not_running"}
                    and cleanup.get("session_removed") is not True
                ):
                    cleanup = self._remove_closed_staged_session(
                        session_dir,
                        staged,
                        cleanup,
                    )
            blockers = [_blocker(exc.code, exc.message, **exc.details)]
            if cleanup is not None and not _cleanup_finished_safely(cleanup):
                cleanup_code = "staged_cleanup_failed"
                if not any(item["code"] == cleanup_code for item in blockers):
                    blockers.append(
                        _blocker(
                            cleanup_code,
                            "Phase 0 exact-path cleanup failed; the session was retained.",
                            cleanup=cleanup,
                        )
                    )
            return {
                "stage": stage,
                "status": "blocked",
                "marker": exc.details.get(
                    "phase0_marker",
                    {
                        "stage": stage,
                        "start_seen": False,
                        "pass_seen": False,
                    },
                ),
                "duration_ms": int(round((time.monotonic() - started) * 1000)),
                "blockers": blockers,
                "cleanup": cleanup,
            }

    def phase0_probe(
        self,
        fixture_pptx: str | os.PathLike[str],
        *,
        group_fixture_pptx: str | os.PathLike[str] | None = None,
        stages: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        """Capture disposable fixture evidence without unlocking host capability."""

        selected: tuple[str, ...] = ()
        evidence: list[dict[str, Any]] = []
        source_before: FileFingerprint | None = None
        source_after: FileFingerprint | None = None
        group_before: FileFingerprint | None = None
        group_after: FileFingerprint | None = None
        host_identity: Mapping[str, Any] | None = None
        try:
            selected = _normalize_phase0_stages(stages)
            fixture = _validate_phase0_fixture(fixture_pptx, fixture_kind="primary")
            group_fixture = (
                _validate_phase0_fixture(group_fixture_pptx, fixture_kind="group")
                if group_fixture_pptx is not None
                else None
            )
            source_before = _fingerprint(fixture)
            group_before = _fingerprint(group_fixture) if group_fixture is not None else None
            runnable_stages = tuple(
                stage
                for stage in selected
                if not (stage == "group" and group_fixture is None)
            )
            if runnable_stages:
                host_identity = self._host_gate()
                self._guard_user_session()
            for stage in selected:
                if stage == "group" and group_fixture is None:
                    evidence.append(
                        {
                            "stage": "group",
                            "status": "not_run",
                            "reason": "group_fixture_absent",
                        }
                    )
                    continue
                stage_fixture = group_fixture if stage == "group" else fixture
                stage_expected = group_before if stage == "group" else source_before
                assert stage_fixture is not None and stage_expected is not None
                result = self._phase0_stage(
                    stage_fixture,
                    stage=stage,
                    expected=stage_expected,
                    host_identity=host_identity,
                )
                evidence.append(result)
                if result.get("status") == "blocked":
                    break
            source_after = _fingerprint(fixture)
            if source_after != source_before:
                raise AdapterFailure(
                    "phase0_source_changed",
                    "Primary Phase 0 fixture changed during the probe.",
                )
            if group_fixture is not None:
                group_after = _fingerprint(group_fixture)
                if group_after != group_before:
                    raise AdapterFailure(
                        "phase0_source_changed",
                        "Group Phase 0 fixture changed during the probe.",
                    )
            if host_identity is not None:
                self._assert_host_unchanged(host_identity)
            blocked = any(item.get("status") == "blocked" for item in evidence)
            return {
                "schema_version": "powerpoint-phase0-probe.v1",
                "host": "powerpoint",
                "status": "blocked" if blocked else "evidence_only",
                "scope": "disposable_fixture_only",
                "unlocks_capability": False,
                "functional_capability_unlocked": False,
                "production_ready": False,
                "captured_at": _utc_now(),
                "fixture_sha256": source_before.sha256,
                "group_fixture_sha256": group_before.sha256 if group_before else None,
                "source_identity_before": _fingerprint_evidence(source_before),
                "source_identity_after": _fingerprint_evidence(source_after),
                "group_source_identity_before": (
                    _fingerprint_evidence(group_before) if group_before else None
                ),
                "group_source_identity_after": (
                    _fingerprint_evidence(group_after) if group_after else None
                ),
                "host_version": host_identity["host_version"] if host_identity else None,
                "capability_fingerprint": (
                    host_identity["capability_fingerprint"] if host_identity else None
                ),
                "stages_requested": list(selected),
                "stages": evidence,
            }
        except AdapterFailure as exc:
            return {
                "schema_version": "powerpoint-phase0-probe.v1",
                "host": "powerpoint",
                "status": "blocked",
                "scope": "disposable_fixture_only",
                "unlocks_capability": False,
                "functional_capability_unlocked": False,
                "production_ready": False,
                "stages_requested": list(selected),
                "stages": evidence,
                "source_identity_before": (
                    _fingerprint_evidence(source_before) if source_before else None
                ),
                "source_identity_after": (
                    _fingerprint_evidence(source_after) if source_after else None
                ),
                "group_source_identity_before": (
                    _fingerprint_evidence(group_before) if group_before else None
                ),
                "group_source_identity_after": (
                    _fingerprint_evidence(group_after) if group_after else None
                ),
                "blockers": [_blocker(exc.code, exc.message, **exc.details)],
            }

    def _staging_copy(self, source: Path, *, expected: FileFingerprint) -> tuple[Path, Path]:
        session_dir = (
            self.home / CONTAINER_RELATIVE / f"session-{uuid.uuid4().hex}"
        )
        session_dir.mkdir(parents=True, exist_ok=False)
        staged = session_dir / source.name
        try:
            _copy_exclusive(source, staged, expected=expected)
            staged_preflight = preflight_pptx(staged)
            if staged_preflight.get("sha256") != expected.sha256:
                raise AdapterFailure(
                    "staging_hash_mismatch",
                    "PowerPoint staging copy does not match the validated source.",
                )
        except (CoreError, AdapterFailure) as exc:
            shutil.rmtree(session_dir, ignore_errors=True)
            if isinstance(exc, AdapterFailure):
                raise
            raise AdapterFailure(
                "unsafe_staging_pptx",
                "PowerPoint staging copy failed PPTX security preflight.",
                cause=exc.code,
            ) from exc
        return session_dir, staged

    def _snapshot_staged(
        self,
        staged: Path,
        *,
        reported_path: Path,
        reported_hash: str,
        host_identity: Mapping[str, Any],
        allow_running: bool = False,
    ) -> dict[str, Any]:
        self._guard_user_session(known_paths=[staged], allow_running=allow_running)
        output = _invoke_runner(self.runner, SNAPSHOT_SCRIPT, [str(staged)])
        primary = _parse_snapshot_output(
            output,
            pptx_path=reported_path,
            pptx_sha256=reported_hash,
            host_version=str(host_identity["host_version"]),
            capability_fingerprint=str(host_identity["capability_fingerprint"]),
        )
        primary.update(_operation_host_binding(host_identity))
        has_groups = any(
            shape.get("shape_type") == 6
            for slide in primary.get("slides", [])
            for shape in slide.get("shapes", [])
        )
        if not has_groups:
            _assert_result_host_binding(primary, host_identity)
            return primary
        link_output = _invoke_runner(
            self.runner,
            GROUP_FLATTEN_FOR_SNAPSHOT_SCRIPT,
            [str(staged)],
        )
        links = _parse_group_links(link_output)
        flattened_output = _invoke_runner(self.runner, SNAPSHOT_SCRIPT, [str(staged)])
        flattened = _parse_snapshot_output(
            flattened_output,
            pptx_path=reported_path,
            pptx_sha256=reported_hash,
            host_version=str(host_identity["host_version"]),
            capability_fingerprint=str(host_identity["capability_fingerprint"]),
        )
        merged = _merge_group_children_snapshot(primary, flattened, links)
        _assert_result_host_binding(merged, host_identity)
        return merged

    def native_snapshot(
        self,
        pptx_path: str | os.PathLike[str],
        run_root: str | os.PathLike[str],
        *,
        allow_running: bool = False,
    ) -> dict[str, Any]:
        session_dir: Path | None = None
        staged: Path | None = None
        result: dict[str, Any]
        cleanup: dict[str, Any] | None = None
        try:
            source = _validate_source(pptx_path)
            _validate_run_root(run_root)
            source_before = _fingerprint(source)
            host_identity = self._production_host_gate()
            self._guard_user_session(allow_running=allow_running)
            session_dir, staged = self._staging_copy(source, expected=source_before)
            snapshot = self._snapshot_staged(
                staged,
                reported_path=source,
                reported_hash=source_before.sha256,
                host_identity=host_identity,
                allow_running=allow_running,
            )
            source_after = _fingerprint(source)
            if not _same_file_fingerprint(source_before, source_after):
                raise AdapterFailure("source_changed", "Source PPTX changed during snapshot.")
            self._assert_host_unchanged(host_identity)
            result = snapshot
        except AdapterFailure as exc:
            result = _blocked(exc.code, exc.message, **exc.details)
        finally:
            cleanup = self._finalize_staged_session(session_dir, staged)
        return _attach_staged_cleanup(result, cleanup)

    def apply_patch(
        self,
        source_pptx: str | os.PathLike[str],
        patch: Mapping[str, Any] | str | os.PathLike[str],
        run_root: str | os.PathLike[str],
        *,
        allow_running: bool = False,
    ) -> dict[str, Any]:
        session_dir: Path | None = None
        staged: Path | None = None
        work_output: Path | None = None
        operation_result: dict[str, Any]
        cleanup: dict[str, Any] | None = None
        try:
            source = _validate_source(source_pptx)
            root = _validate_run_root(run_root)
            source_before = _fingerprint(source)
            host_identity = self._production_host_gate()
            payload = _load_patch(patch)
            validated = _validate_patch_payload(payload, source, source_before.sha256)
            requires_vba = [
                {"index": op["index"], "op": op["op"], "reason": "compiled_ppam_not_installed"}
                for op in validated["operations"]
                if op["op"] in VBA_REQUIRED_OPS
            ]
            if requires_vba:
                return {
                    "schema_version": SCHEMA_VERSION,
                    "host": "powerpoint",
                    "status": "requires_vba",
                    **_operation_host_binding(host_identity),
                    "source_path": str(source),
                    "source_sha256_before": source_before.sha256,
                    "requires_vba": requires_vba,
                    "vba_source": "assets/powerpoint/GordenIncrementalSafeAdapter.bas",
                    "ppam_installed": False,
                }

            self._guard_user_session(allow_running=allow_running)
            session_dir, staged = self._staging_copy(source, expected=source_before)
            initial_snapshot = self._snapshot_staged(
                staged,
                reported_path=source,
                reported_hash=source_before.sha256,
                host_identity=host_identity,
                allow_running=allow_running,
            )
            if initial_snapshot.get("status") != "passed":
                raise AdapterFailure(
                    "snapshot_unsupported",
                    "Critical native properties are unavailable; patching is unsafe.",
                    unsupported=initial_snapshot.get("unsupported_critical", []),
                )

            resolved: list[tuple[Mapping[str, Any], Mapping[str, Any], list[str]]] = []
            for operation in validated["operations"]:
                shape = _resolve_target(initial_snapshot, operation)
                _validate_delete_target_kind(operation, shape)
                resolved.append((operation, shape, _operation_args(operation, shape)))

            for _, _, args in resolved:
                self._guard_user_session(known_paths=[staged], allow_running=allow_running)
                response = _invoke_runner(
                    self.runner,
                    APPLY_OPERATION_SCRIPT,
                    [str(staged), *args],
                )
                if response.strip() != "OK":
                    raise AdapterFailure("unexpected_apply_response", "PowerPoint did not confirm the operation.")

            staged_hash = _sha256(staged)
            final_snapshot = self._snapshot_staged(
                staged,
                reported_path=source,
                reported_hash=staged_hash,
                host_identity=host_identity,
                allow_running=allow_running,
            )
            if final_snapshot.get("status") != "passed":
                raise AdapterFailure(
                    "final_snapshot_unsupported",
                    "Patched candidate lacks required native properties.",
                    unsupported=final_snapshot.get("unsupported_critical", []),
                )

            source_after = _fingerprint(source)
            if not _same_file_fingerprint(source_before, source_after):
                raise AdapterFailure("source_changed", "Source PPTX hash/mtime changed; work output was not released.")

            self._assert_host_unchanged(host_identity)
            try:
                work_output = _work_output_path(source, root, staged_hash)
                _copy_exclusive_managed_output(staged, work_output)
            except AdapterFailure:
                raise
            except OSError as exc:
                raise AdapterFailure(
                    "work_output_failed",
                    "PowerPoint work output could not be created safely.",
                    errno=exc.errno,
                ) from exc
            output_hash = _sha256(work_output)
            if output_hash != staged_hash:
                work_output.unlink(missing_ok=True)
                raise AdapterFailure("work_output_hash_mismatch", "PowerPoint work copy failed integrity verification.")
            final_snapshot["pptx_path"] = str(work_output)
            operation_result = {
                "schema_version": SCHEMA_VERSION,
                "host": "powerpoint",
                "status": "applied",
                **_operation_host_binding(host_identity),
                "source_path": str(source),
                "input_sha256": source_before.sha256,
                "source_sha256_before": source_before.sha256,
                "source_sha256_after": source_after.sha256,
                "source_mtime_ns_before": source_before.mtime_ns,
                "source_mtime_ns_after": source_after.mtime_ns,
                "output_path": str(work_output),
                "output_sha256": output_hash,
                "candidate_sha256": output_hash,
                "applied_operations": len(resolved),
                "operations_applied": len(resolved),
                "operation_count": len(resolved),
                "snapshot": final_snapshot,
            }
        except AdapterFailure as exc:
            if work_output is not None and work_output.exists():
                work_output.unlink()
            operation_result = _blocked(exc.code, exc.message, **exc.details)
        finally:
            cleanup = self._finalize_staged_session(session_dir, staged)
        final_result = _attach_staged_cleanup(operation_result, cleanup)
        if final_result.get("status") == "blocked" and work_output is not None and work_output.exists():
            work_output.unlink()
        return final_result

    def _render_preview(
        self,
        pptx: Path,
        run_root: Path,
        *,
        allow_running: bool,
    ) -> Path:
        source_before = _fingerprint(pptx)
        session_dir, staged = self._staging_copy(pptx, expected=source_before)
        published_preview: Path | None = None
        operation_error: Exception | None = None
        cleanup: dict[str, Any] | None = None
        try:
            try:
                self._guard_user_session(known_paths=[staged], allow_running=allow_running)
                sha = source_before.sha256
                container_preview = session_dir / f"preview-{uuid.uuid4().hex}.pdf"
                response = _invoke_runner(
                    self.runner,
                    RENDER_PDF_SCRIPT,
                    [str(staged), str(container_preview)],
                )
                if (
                    response.strip() != "OK"
                    or container_preview.is_symlink()
                    or not container_preview.is_file()
                    or container_preview.stat().st_size == 0
                ):
                    raise AdapterFailure("preview_failed", "PowerPoint did not produce a non-empty PDF preview.")
                try:
                    published_preview = _native_preview_path(run_root, sha)
                    _copy_exclusive_managed_output(container_preview, published_preview)
                except AdapterFailure:
                    raise
                except OSError as exc:
                    raise AdapterFailure(
                        "preview_publish_failed",
                        "PowerPoint preview could not be published safely.",
                        errno=exc.errno,
                    ) from exc
                try:
                    integrity_ok = (
                        published_preview.is_file()
                        and not published_preview.is_symlink()
                        and published_preview.stat().st_size > 0
                        and _sha256(published_preview) == _sha256(container_preview)
                    )
                except OSError as exc:
                    raise AdapterFailure(
                        "preview_publish_integrity_failed",
                        "Published PowerPoint preview could not be verified.",
                        errno=exc.errno,
                    ) from exc
                if not integrity_ok:
                    raise AdapterFailure(
                        "preview_publish_integrity_failed",
                        "Published PowerPoint preview failed integrity verification.",
                    )
                if not _same_file_fingerprint(source_before, _fingerprint(pptx)):
                    raise AdapterFailure("source_changed", "PPTX changed during preview rendering.")
            except Exception as exc:
                operation_error = exc
        finally:
            cleanup = self._finalize_staged_session(session_dir, staged)

        if not _cleanup_finished_safely(cleanup):
            if published_preview is not None:
                published_preview.unlink(missing_ok=True)
            primary: dict[str, Any] | None = None
            if isinstance(operation_error, AdapterFailure):
                primary = {
                    "code": operation_error.code,
                    "message": operation_error.message,
                    "details": operation_error.details,
                }
            elif operation_error is not None:
                primary = {"code": "unexpected_error", "message": str(operation_error)}
            raise AdapterFailure(
                "staged_cleanup_failed",
                "PowerPoint preview staging cleanup did not complete safely.",
                cleanup=cleanup,
                operation_failure=primary,
            )
        if operation_error is not None:
            if published_preview is not None:
                published_preview.unlink(missing_ok=True)
            if isinstance(operation_error, AdapterFailure):
                details = dict(operation_error.details)
                details["staged_cleanup"] = cleanup
                raise AdapterFailure(operation_error.code, operation_error.message, **details)
            raise operation_error
        assert published_preview is not None
        return published_preview

    @staticmethod
    def _b9_preview(
        evidence: Mapping[str, Any],
        *,
        run_root: Path,
        candidate_sha256: str,
    ) -> tuple[Path, str]:
        if evidence.get("host") != "powerpoint":
            raise AdapterFailure(
                "b9_evidence_host_mismatch",
                "B9 evidence must identify host='powerpoint'.",
            )
        evidence_hash = evidence.get("candidate_sha256") or evidence.get("pptx_sha256")
        if evidence.get("status") != "passed" or evidence_hash != candidate_sha256:
            raise AdapterFailure(
                "b9_evidence_mismatch",
                "B9 evidence must be passed and bound to the same PPTX SHA-256.",
            )
        preview_value = evidence.get("preview_path")
        preview_hash = evidence.get("preview_sha256")
        if not isinstance(preview_value, str) or not isinstance(preview_hash, str):
            raise AdapterFailure(
                "b9_preview_missing",
                "B9 evidence must bind the exact PowerPoint preview path and SHA-256.",
            )
        raw = Path(preview_value).expanduser()
        if not raw.is_absolute() or raw.is_symlink():
            raise AdapterFailure(
                "unsafe_b9_preview",
                "B9 preview must be an absolute, non-symlink managed artifact.",
            )
        try:
            managed_dir = run_root
            for component in (".gorden-incremental", "native", "powerpoint"):
                managed_dir = managed_dir / component
                directory_info = os.lstat(managed_dir)
                if (
                    not stat.S_ISDIR(directory_info.st_mode)
                    or stat.S_ISLNK(directory_info.st_mode)
                    or directory_info.st_uid != os.getuid()
                ):
                    raise ValueError("unsafe managed preview directory")
            managed_dir = managed_dir.resolve(strict=True)
            preview = raw.resolve(strict=True)
            if preview.parent != managed_dir:
                raise ValueError("preview is outside the PowerPoint native directory")
            preview_info = os.lstat(preview)
            if (
                not stat.S_ISREG(preview_info.st_mode)
                or stat.S_ISLNK(preview_info.st_mode)
                or preview_info.st_uid != os.getuid()
                or preview_info.st_size <= 0
            ):
                raise ValueError("preview is not an owned non-empty regular file")
        except (OSError, ValueError) as exc:
            raise AdapterFailure(
                "unsafe_b9_preview",
                "B9 preview must be an existing regular artifact in the managed PowerPoint native directory.",
            ) from exc
        if (
            not preview.is_file()
            or preview.is_symlink()
            or preview.suffix.lower() not in {".png", ".jpg", ".jpeg", ".pdf"}
        ):
            raise AdapterFailure("invalid_b9_preview", "B9 preview type is not accepted.")
        try:
            actual_hash = _sha256(preview)
        except OSError as exc:
            raise AdapterFailure(
                "unsafe_b9_preview",
                "B9 preview could not be read safely.",
            ) from exc
        if actual_hash != preview_hash:
            raise AdapterFailure("b9_preview_hash_mismatch", "B9 preview hash does not match its evidence.")
        return preview, actual_hash

    def validate(
        self,
        pptx_path: str | os.PathLike[str],
        run_root: str | os.PathLike[str],
        *,
        allow_running: bool = False,
        b9_evidence: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        try:
            source = _validate_source(pptx_path)
            root = _validate_run_root(run_root)
            before = _fingerprint(source)
            host_identity = self._production_host_gate()
            snapshot = self.native_snapshot(source, root, allow_running=allow_running)
            if snapshot.get("status") != "passed":
                return {
                    **_blocked(
                        "native_snapshot_failed",
                        "PowerPoint native snapshot did not pass all critical properties.",
                    ),
                    "pptx_sha256": before.sha256,
                    "snapshot": snapshot,
                }
            _assert_result_host_binding(snapshot, host_identity)
            generated_preview = b9_evidence is None
            if b9_evidence is None:
                preview = self._render_preview(source, root, allow_running=allow_running)
                preview_sha256 = _sha256(preview)
            else:
                preview, preview_sha256 = self._b9_preview(
                    b9_evidence,
                    run_root=root,
                    candidate_sha256=before.sha256,
                )
            after = _fingerprint(source)
            if not _same_file_fingerprint(before, after):
                if generated_preview:
                    preview.unlink(missing_ok=True)
                raise AdapterFailure("source_changed", "Validation changed the candidate PPTX.")
            self._assert_host_unchanged(host_identity)
            if not b9_evidence:
                return {
                    **_blocked(
                        "b9_evidence_required",
                        "Native validation passed, but independent B9 evidence is still required.",
                    ),
                    "pptx_sha256": before.sha256,
                    "snapshot": snapshot,
                    "preview_path": str(preview),
                    "preview_sha256": preview_sha256,
                    **_operation_host_binding(host_identity),
                }
            return {
                "schema_version": SCHEMA_VERSION,
                "host": "powerpoint",
                "status": "passed",
                **_operation_host_binding(host_identity),
                "validated_at": _utc_now(),
                "pptx_path": str(source),
                "pptx_sha256": before.sha256,
                "snapshot": snapshot,
                "preview_path": str(preview),
                "preview_sha256": preview_sha256,
                "b9_evidence": dict(b9_evidence),
            }
        except AdapterFailure as exc:
            return _blocked(exc.code, exc.message, **exc.details)


def doctor(
    *,
    runner: Runner | Callable[..., Any] | None = None,
    app_path: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    return PowerPointAdapter(runner=runner, app_path=app_path).doctor()


def cleanup_staged_presentation(
    staged_path: str | os.PathLike[str],
    *,
    runner: Runner | Callable[..., Any] | None = None,
    app_path: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    return PowerPointAdapter(runner=runner, app_path=app_path).cleanup_staged_presentation(
        staged_path
    )


def phase0_probe(
    fixture_pptx: str | os.PathLike[str],
    *,
    group_fixture_pptx: str | os.PathLike[str] | None = None,
    stages: Sequence[str] | None = None,
    runner: Runner | Callable[..., Any] | None = None,
    app_path: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    return PowerPointAdapter(runner=runner, app_path=app_path).phase0_probe(
        fixture_pptx,
        group_fixture_pptx=group_fixture_pptx,
        stages=stages,
    )


def native_snapshot(
    pptx_path: str | os.PathLike[str],
    run_root: str | os.PathLike[str],
    *,
    runner: Runner | Callable[..., Any] | None = None,
    allow_running: bool = False,
) -> dict[str, Any]:
    return PowerPointAdapter(runner=runner).native_snapshot(
        pptx_path, run_root, allow_running=allow_running
    )


def apply_patch(
    source_pptx: str | os.PathLike[str],
    patch: Mapping[str, Any] | str | os.PathLike[str],
    run_root: str | os.PathLike[str],
    *,
    runner: Runner | Callable[..., Any] | None = None,
    allow_running: bool = False,
) -> dict[str, Any]:
    return PowerPointAdapter(runner=runner).apply_patch(
        source_pptx, patch, run_root, allow_running=allow_running
    )


def validate(
    pptx_path: str | os.PathLike[str],
    run_root: str | os.PathLike[str],
    *,
    runner: Runner | Callable[..., Any] | None = None,
    allow_running: bool = False,
    b9_evidence: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    return PowerPointAdapter(runner=runner).validate(
        pptx_path,
        run_root,
        allow_running=allow_running,
        b9_evidence=b9_evidence,
    )


__all__ = [
    "APPLE_SCRIPT_OPS",
    "CLEANUP_STAGED_PRESENTATION_SCRIPT",
    "PHASE0_PROBE_SCRIPT",
    "PHASE0_STAGES",
    "VBA_REQUIRED_OPS",
    "PowerPointAdapter",
    "apply_patch",
    "cleanup_staged_presentation",
    "doctor",
    "native_snapshot",
    "phase0_probe",
    "validate",
]
