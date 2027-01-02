"""Tests for ``utilities/generate_buyer_presentation.py``.

The buyer deck is a generated sales artefact.  These tests hold its 15-slide
structure, the Undo Tag Edits callouts and the ``--output`` CLI path so future
edits cannot silently drop the safety story or the reproducible build.

Changed in 3.6.0: new file - locks the generated 15-slide buyer deck, its Undo
callouts, CLI write path, measured figures against the tree and sale pack, every
quoted sale-pack figure occurrence, and the commit-history card against
``git rev-list --count HEAD``.

Changed in 3.7.0: the Markdown-line comment lock names the 3.7.0 figure
(58,935 exact at 3.7.0) after the WP-7 stage 2 tree refresh.

Changed in 3.8.0: the Markdown-line comment lock names the 3.8.0 figure
(59,138 exact at 3.8.0) after the WP-9 tree refresh, and the superseded
figures list covers the 3.7.0 sale-pack figures.

Changed in 3.8.0: refreshes the sale-pack figures and the commit card for the
D52 tree (886 commits in 93 days).

Changed in 3.8.0: refreshes the sale-pack figures and the commit card for the
D54 tree (888 commits in 93 days) and adds the D53 figures to the superseded
list.

Changed in 3.8.0: refreshes the sale-pack figures for the WP-11 tree and adds
the WP-10 figures to the superseded list.

Changed in 3.8.0: refreshes the figures again after the WP-11 audit
(16,679 collected tests, 437,417 total lines) and supersedes the earlier
WP-11 values.

Changed in 3.8.0: refreshes the sale-pack figures for the WP-12 tree
(16,729 collected tests, 439,178 total lines) and adds the WP-11 figures to
the superseded list.

Changed in 4.1.0: refreshes the superseded figure list for the Channel Tools,
Track Splitter, Tag-Based File Reorganizer, CD Ripper and Album Art Normalizer
trees, replaces the Markdown source-comment lock with a figure constant, checks
the deck's constants against the live tree and derives the commit day span from
git history instead of a constant.

Changed in 4.1.0: refreshes the sale-pack figures for the Music Format Converter
parity tree (195,758 production lines, 251,448 test lines, 447,206 total,
16,949 collected tests, 593 modules, 61,852 Markdown lines, replacement range
£287k - 839k, central ~447k) and adds the superseded W2-4 figures.

Changed in 4.1.0: refreshes the sale-pack figures for the Audio Fingerprinter
parity tree (196,332 production lines, 252,715 test lines, 449,047 total,
17,026 collected tests, 596 modules, 61,920 Markdown lines, replacement range
£289k - 842k, central ~449k) and adds the superseded W2-5 figures.

Changed in 4.1.0: refreshes the sale-pack figures after the Audio Fingerprinter
Max Length shared-preference fix (196,452 production lines, 252,917 test lines,
449,369 total, 17,040 collected tests, 596 modules, 61,932 Markdown lines,
replacement range £289k - 843k, central ~449k) and adds the superseded W2-6
figures.

Changed in 4.1.0: refreshes the sale-pack figures after the parameter
consistency audit (197,426 production lines, 254,479 test lines, 451,905
total, 17,121 collected tests, 597 modules, 62,063 Markdown lines, replacement
range £291k - 847k, central ~452k) and adds the superseded audit figures.

Changed in 4.1.0: refreshes the sale-pack figures after Metadata Scrubber
parameter parity (W3-1) (197,757 production lines, 255,287 test lines, 453,044
total, 17,154 collected tests, 599 modules, 62,118 Markdown lines, replacement
range £291k - 849k, central ~453k) and adds the superseded audit figures.

Changed in 4.1.0: refreshes the sale-pack figures after ReplayGain Analyzer
parameter parity (W3-2) (198,181 production lines, 256,374 test lines, 454,555
total, 17,206 collected tests, 601 modules, 62,179 Markdown lines, replacement
range £292k - 852k, central ~455k) and adds the superseded W3-1 figures.

Changed in 4.1.0: refreshes the sale-pack figures after Album Genre Tagger
parameter parity (W3-3) (198,472 production lines, 257,218 test lines, 455,690
total, 17,246 collected tests, 603 modules, 62,226 Markdown lines, replacement
range £293k - 854k, central ~456k) and adds the superseded W3-2 figures.

Changed in 4.1.0: refreshes the sale-pack figures after Album Art Sync
parameter parity (W3-4) (198,941 production lines, 258,459 test lines, 457,400
total, 17,286 collected tests, 606 modules, 62,292 Markdown lines, replacement
range £294k - 858k, central ~457k) and adds the superseded W3-3 figures.

Changed in 4.1.0: refreshes the sale-pack figures after BPM Analyzer
parameter parity (W3-5) (199,582 production lines, 259,599 test lines, 459,181
total, 17,323 collected tests, 608 modules, 62,357 Markdown lines, replacement
range £295k - 861k, central ~459k) and adds the superseded W3-4 figures.

Changed in 4.1.0: refreshes the sale-pack figures after Key Detector
parameter parity (W3-6) (200,222 production lines, 260,576 test lines, 460,798
total, 17,366 collected tests, 610 modules, 62,420 Markdown lines, replacement
range £296k - 864k, central ~461k) and adds the superseded W3-5 figures.

Changed in 4.1.0: refreshes the sale-pack figures after the W3-6 audit and
the audit-after-each-step rule (200,255 production lines, 260,601 test lines,
460,856 total, 17,366 collected tests, 610 modules, 62,430 Markdown lines,
replacement range £296k - 864k, central ~461k) and adds the superseded W3-6
figures.

Changed in 4.1.0: refreshes the sale-pack figures after Mood Analyzer
parameter parity (W3-7) (200,617 production lines, 261,556 test lines, 462,173
total, 17,402 collected tests, 612 modules, 62,492 Markdown lines, replacement
range £297k - 867k, central ~462k) and adds the superseded W3-6 audit figures.

Changed in 4.1.0: refreshes the sale-pack figures after Lyrics Manager
parameter parity (W3-8) and its audit (201,199 production lines, 263,031 test
lines, 464,230 total, 17,481 collected tests, 614 modules, 62,576 Markdown
lines, replacement range £298k - 870k, central ~464k) and adds superseded W3-8.

Changed in 4.1.0: refreshes the sale-pack figures after Tempo Analyzer
parameter parity (W3-9) (201,447 production lines, 263,740 test lines, 465,187
total, 17,523 collected tests, 615 modules, 62,635 Markdown lines, replacement
range £299k - 872k, central ~465k) and adds superseded W3-9 figures.

Changed in 4.1.0: refreshes the sale-pack figures after Genre Sync parameter
parity (W3-10) (201,689 production lines, 264,415 test lines, 466,104 total,
17,565 collected tests, 617 modules, 62,684 Markdown lines, replacement range
£300k - 874k, central ~466k) and adds superseded W3-9 figures.

Changed in 4.1.0: refreshes the sale-pack figures after Tag Field Updater
parameter parity (W4-3) (203,824 production lines, 268,969 test lines,
472,793 total, 17,770 collected tests, 624 modules, 62,917 Markdown lines,
replacement range £304k - 886k, central ~473k) and adds the superseded W4-2
figures.

Changed in 4.1.0: refreshes the sale-pack figures after the Phase 4 code
review (203,822 production lines, 269,088 test lines, 472,910 total, 17,776
collected tests, 624 modules, 62,942 Markdown lines, replacement range
£304k - 887k, central ~473k) and adds the superseded W4-3 figures.

Changed in 4.1.0: refreshes the sale-pack figures after Audio Joiner
parameter parity (W4-4) (204,588 production lines, 270,564 test lines,
475,152 total, 17,863 collected tests, 627 modules, 63,010 Markdown lines,
replacement range £305k - 891k, central ~475k) and adds the superseded
Phase 4 review figures.

Changed in 4.1.0: refreshes the sale-pack figures after the Audio Joiner
segment-editor polish (204,661 production lines, 270,696 test lines,
475,357 total, 17,867 collected tests, 627 modules, 63,014 Markdown lines,
replacement range £306k - 891k, central ~475k) and adds the superseded W4-4
figures.

Changed in 4.1.0: refreshes the sale-pack figures after Stem Separator
parameter parity (W4-5) (205,663 production lines, 272,508 test lines,
478,171 total, 17,916 collected tests, 630 modules, 63,109 Markdown lines,
replacement range £307k - 897k, central ~478k) and adds the superseded W4-4
polish figures.

Changed in 4.1.0: refreshes the sale-pack figures after the W4-5 audit
fixes (205,590 production lines, 272,677 test lines, 478,267 total, 17,923
collected tests, 630 modules, 63,109 Markdown lines, replacement range
£307k - 897k, central ~478k) and adds the superseded W4-5 figures.

Changed in 4.1.0: refreshes the sale-pack figures after Waveform Editor
parameter parity (W4-6) (206,253 production lines, 274,128 test lines,
480,381 total, 17,972 collected tests, 633 modules, 63,217 Markdown lines,
replacement range £309k - 901k, central ~480k) and adds the superseded W4-5
figures.

Changed in 4.1.0: refreshes the sale-pack figures after Spectral Viewer
parameter parity (W4-7) and its audit (206,965 production lines, 275,894 test
lines, 482,859 total, 18,070 collected tests, 636 modules, 63,327 Markdown
lines, replacement range £310k - 905k, central ~483k) and adds the superseded
W4-7 audit figures.

Changed in 4.1.0: locks the buyer deck's coverage-floor card to pyproject.toml's
fail_under and refreshes the sale-pack figures for the raised-floor tree.

Changed in 4.1.0: refreshes the sale-pack figures after Duplicate Finder
parameter parity (W4-8) (207,487 production lines, 277,460 test lines,
484,947 total, 18,160 collected tests, 639 modules, 63,415 Markdown lines,
replacement range £312k - 909k, central ~485k) and adds the superseded W4-7
audit figures.

Changed in 4.1.0: refreshes the sale-pack figures after Library Statistics
Dashboard parameter parity (W4-9) and its follow-up (207,935 production lines,
279,298 test lines, 487,233 total, 18,249 collected tests, 642 modules,
63,519 Markdown lines, replacement range £313k - 914k, central ~487k) and adds
the superseded W4-9 figures.

Changed in 4.1.0: refreshes the sale-pack figures after Artwork Extractor
parameter parity (W4-10) (208,309 production lines, 280,213 test lines,
488,522 total, 18,314 collected tests, 646 modules, 63,619 Markdown lines,
replacement range £314k - 916k, central ~489k) and adds the superseded W4-9
figures.

Changed in 4.1.0: refreshes the sale-pack figures after CUE Sheet Generator
parameter parity (W4-11) (208,742 production lines, 281,260 test lines,
490,002 total, 18,368 collected tests, 650 modules, 63,704 Markdown lines,
replacement range £315k - 919k, central ~490k) and adds the superseded W4-10
figures.

Changed in 4.1.0: refreshes the sale-pack figures after the CI floor fix
(208,750 production lines, 281,385 test lines, 490,135 total, 18,369
collected tests, 650 modules, 63,732 Markdown lines, replacement range
£315k - 919k, central ~490k) and adds the superseded W4-11 figures.

Changed in 4.1.0: refreshes the sale-pack figures after Pitch / Time parameter
parity (W4-12) (209,170 production lines, 282,434 test lines, 491,604 total,
18,411 collected tests, 654 modules, 63,805 Markdown lines, replacement range
£316k - 922k, central ~492k) and adds the superseded CI floor figures.

Changed in 4.1.0: refreshes the sale-pack figures after Tag Editor card note and
parity entry (W4-13) (209,201 production lines, 282,543 test lines, 491,744
total, 18,416 collected tests, 654 modules, 63,823 Markdown lines, replacement
range £316k - 922k, central ~492k) and adds the superseded W4-12 figures.

Changed in 4.1.0: refreshes the sale-pack figures after ASX Playlist Extractor
parameter parity (W4-14) (209,423 production lines, 283,434 test lines,
492,857 total, 18,461 collected tests, 657 modules, 63,861 Markdown lines,
replacement range £317k - 924k, central ~493k) and adds the superseded W4-13
figures.

Changed in 4.1.0: refreshes the sale-pack figures after Audio Refinery embedded
stage-mode parity (W5-1) (209,462 production lines, 283,713 test lines,
493,175 total, 18,466 collected tests, 657 modules, 63,899 Markdown lines,
replacement range £317k - 925k, central ~493k) and adds the superseded W4-14
figures.

Changed in 4.1.0: refreshes the sale-pack figures after the Audio Refinery
standalone SELECT ALL and Clear Logs fix (209,596 production lines, 284,148
test lines, 493,744 total, 18,480 collected tests, 657 modules, 63,944
Markdown lines, replacement range £317k - 926k, central ~494k) and adds the
superseded W5-1 figures.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

import click
import pytest
from pptx import Presentation

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from audio_suite_shared import cli_app, undo_records  # noqa: E402
from audio_suite_shared.audio_formats import FORMAT_MATRIX  # noqa: E402
from audio_suite_shared.platform_support import windows_only_tools  # noqa: E402
from audio_suite_shared.tool_plugin import (  # noqa: E402
    get_registry,
    utility_tab_manifests,
)
from utilities import (  # noqa: E402
    build_user_guides as guide_builder,
)
from utilities import (
    generate_buyer_presentation as gen,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SALE_DIR = REPO_ROOT / "sale"

#: Figures quoted by earlier revisions; a sale source must not keep them.
SUPERSEDED_FIGURES = (
    "15,596",
    "15,599",
    "15,633",
    "15,636",
    "15,659",
    "175,709",
    "176,507",
    "225,735",
    "226,091",
    "226,825",
    "401,444",
    "401,800",
    "403,332",
    "12,523",
    "12,527",
    "12,550",
    "58,171",
    "58,183",
    "58,275",
    "5,735",
    "5,740",
    "7,299",
    "7,305",
    "10,036",
    "10,045",
    "258,071",
    "258,300",
    "752,708",
    "753,375",
    "7,266",
    "~£401,000",
    "£258k / £401k",
    "£26k–£225k",
    "£26k–£226k",
    "£401k",
    "£258,000",
    # £259k is a live current fraction (30% of the high band).
    "£402k",
    "£403k",
    "£753k",
    "£756k",
    "177k",
    "177,000",
    "850 commits",
    "852 commits",
    "865 commits",
    "867 commits",
    "180,064",
    "231,345",
    "411,409",
    "12,739",
    "15,971",
    "58,474",
    "1,697",
    "5,877",
    "7,480",
    "10,285",
    "264,477",
    "771,392",
    "£264,000 – £771,000",
    "£264k–£771k",
    "£61k–£102k",
    "£26k–£231k",
    "87 days",
    "181,346",
    "12,890",
    "234,331",
    "16,130",
    "58,739",
    "415,677",
    "59,036",
    "7,558",
    "10,392",
    "267,000",
    "267k–£779k",
    "779,000",
    "267,221",
    "779,394",
    "£62k–£103k",
    "876 commits",
    "184,034",
    "236,418",
    "420,452",
    "12,968",
    "16,248",
    "58,935",
    "184,000",
    "184k",
    "270,000",
    "788,000",
    "£269k",
    "£420k",
    "£788k",
    "270,291",
    "788,348",
    "6,006",
    "7,645",
    "10,511",
    "59,138",
    "189,969",
    "239,800",
    "13,120",
    "16,433",
    "429,769",
    "6,140",
    "7,814",
    "10,744",
    "276,280",
    "805,817",
    "190,072",
    "240,011",
    "13,131",
    "16,444",
    "59,152",
    "430,083",
    "6,144",
    "7,820",
    "10,752",
    "276,482",
    "806,406",
    "276,000",
    "806,000",
    "806k",
    "191,538",
    "241,789",
    "13,199",
    "16,515",
    "59,443",
    "433,327",
    "6,190",
    "7,879",
    "10,833",
    "278,567",
    "812,488",
    "812,000",
    "£812k",
    "£433k",
    "£64k–£108k",
    "886 commits",
    "192,275",
    "243,543",
    "13,268",
    "16,600",
    "59,573",
    "578",
    "192k",
    "192,000",
    "244k",
    "1,728",
    "435,818",
    "6,226",
    "7,924",
    "10,895",
    "280,169",
    "817,159",
    "£280k",
    "£436k",
    "£817k",
    "£280,000",
    "£817,000",
    "£436,000",
    "~£436,000",
    "£28k–£245k",
    "£65k–£108k",
    "192,656",
    "244,574",
    "13,323",
    "16,674",
    "437,230",
    "6,246",
    "7,950",
    "10,931",
    "281,076",
    "819,806",
    "192,740",
    "244,677",
    "13,328",
    "16,679",
    "59,657",
    "580",
    "437,417",
    "6,249",
    "7,953",
    "10,935",
    "281,197",
    "820,157",
    "£281k",
    "£820k",
    "£437k",
    "£281,000",
    "£820,000",
    "£437,000",
    "~£437,000",
    "£28k–£246k",
    "£281k–£820k",
    "245k",
    "1,731",
    "193,084",
    "193,000",
    "193k",
    "246,099",
    "13,378",
    "16,729",
    " 581 ",
    "59,795",
    "439,183",
    "282,332",
    "823,468",
    # W4-13 moves the live test figure to 283k; 281k and 282k are superseded.
    "281k",
    "823k",
    "439k",
    "282,000",
    "823,000",
    "439,000",
    "6,274",
    "7,985",
    "10,980",
    "£28k–£247k",
    "£65k–£109k",
    "1,732",
    "1.27 : 1",
    "893 commits",
    "49 PLAN",
    "5 AUDIT",
    "54 decision records",
    "193,874",
    "247,308",
    "13,436",
    "16,794",
    "584",
    "61,563",
    "441,182",
    "6,303",
    "8,021",
    "11,030",
    "283,617",
    "827,216",
    "827k",
    "827,000",
    "193,981",
    "247,384",
    "13,438",
    "16,796",
    "441,365",
    "6,305",
    "11,034",
    "283,735",
    "827,559",
    "193,985",
    "247,414",
    "13,439",
    "16,797",
    "441,399",
    "8,025",
    "283,756",
    "827,623",
    "1,739",
    "193,998",
    "247,427",
    "13,440",
    "585",
    "61,579",
    "16,798",
    "441,425",
    "6,306",
    "8,026",
    "11,036",
    "283,773",
    "827,672",
    "828k",
    "828,000",
    "441k",
    "441,000",
    "247k",
    "194,433",
    "248,118",
    "13,459",
    "586",
    "61,608",
    "16,817",
    "442,551",
    "6,322",
    "8,046",
    "11,064",
    "284,497",
    "829,783",
    "1,743",
    "194,447",
    "248,323",
    "442,770",
    "11,069",
    "284,638",
    "830,194",
    "61,612",
    "194,390",
    "194,000",
    "194k",
    "248,333",
    "248k",
    "13,466",
    "587",
    "16,826",
    "61,616",
    "61,600",
    "442,723",
    "442,000",
    "442k",
    "284,608",
    "830,106",
    "830,000",
    "830k",
    "443,000",
    "443k",
    "6,325",
    "8,050",
    "11,068",
    "1.27 : 1",
    "£28k–£249k",
    "£285k–£830k",
    "£285k - 830k (central ~443k)",
    "194,757",
    "249,162",
    "13,494",
    "588",
    "16,854",
    "61,701",
    "61,700",
    "249k",
    "443,919",
    "6,342",
    "8,071",
    "11,098",
    "285,376",
    "832,348",
    "£285k–£832k",
    "£285k - 832k (central ~444k)",
    "£285,000",
    "£832,000",
    "£444,000",
    "~£444,000",
    "£444k",
    "£285k / £444k / £832k",
    "£66k–£110k",
    "195,162",
    "249,859",
    "13,520",
    "16,880",
    "445,021",
    "6,357",
    "8,091",
    "11,126",
    "286,085",
    "834,414",
    "£286k–£834k",
    "£286k - 834k (central ~445k)",
    "£285,000",
    "£834,000",
    "£834k",
    "£286k / £445k / £834k",
    "195,201",
    "249,891",
    "13,521",
    "16,881",
    "589",
    "445,092",
    "6,358",
    "8,093",
    "11,127",
    "286,131",
    "834,548",
    "195k",
    "195,000",
    "250k",
    "61,751",
    "£286k",
    "£835k",
    "£445k",
    "£286k–£835k",
    "£286k - 835k (central ~445k)",
    "£286k / £445k / £835k",
    "~£445,000",
    "£29k–£250k",
    "195,596",
    "250,557",
    "13,556",
    "16,923",
    "591",
    "61,802",
    "1,753",
    "446,153",
    "6,374",
    "8,112",
    "11,154",
    "286,813",
    "836,537",
    "446k",
    "837k",
    "446,000",
    "837,000",
    "£29k–£251k",
    "£66k–£111k",
    "£287k - 837k (central ~446k)",
    "1.28 : 1",
    "195,758",
    "251,448",
    "13,582",
    "16,949",
    "593",
    "61,852",
    "447,206",
    "6,389",
    "8,131",
    "11,180",
    "287,490",
    "838,511",
    "287,000",
    "447,000",
    "839,000",
    "£287k",
    "£447k",
    "£839k",
    "£287,000 – £839,000",
    "~£447,000",
    "£287k–£839k",
    "£287k / £447k / £839k",
    "£67k–£111k",
    "£287k - 839k (central ~447k)",
    "251k",
    "196,332",
    "252,715",
    "13,659",
    "17,026",
    "61,920",
    "449,047",
    "6,415",
    "8,164",
    "11,226",
    "288,673",
    "841,963",
    "288,000",
    "842,000",
    "£288k",
    "£842k",
    "£289,000 – £842,000",
    "£289k–£842k",
    "£289k / £449k / £842k",
    "£289k - 842k (central ~449k)",
    "196,452",
    "252,917",
    "13,673",
    "17,040",
    "61,932",
    "61,900",
    "596",
    "449,369",
    "6,420",
    "8,170",
    "11,234",
    "288,880",
    "842,567",
    "£289k",
    "£449k",
    "£843k",
    "£289,000 – £843,000",
    "£289k–£843k",
    "£289k / £449k / £843k",
    "£289k - 843k (central ~449k)",
    "196k",
    "196,000",
    "253k",
    "£29k–£253k",
    "197,268",
    "254,112",
    "13,728",
    "17,111",
    "451,380",
    "197,177",
    "253,780",
    "450,957",
    "17,084",
    "61,981",
    "197,184",
    "253,809",
    "450,993",
    "6,448",
    "8,207",
    "11,284",
    "290,173",
    "846,338",
    "£290,173",
    "£451,380",
    "£846,338",
    "£451k",
    "£846k",
    "£290k–£846k",
    "£290k - 846k (central ~451k)",
    "254,462",
    "451,888",
    "61,995",
    "290,499",
    "847,290",
    "£290k–£847k",
    "£290k - 847k (central ~452k)",
    "£290,000 – £847,000",
    "£290k / £452k / £847k",
    "197,426",
    "254,479",
    "451,905",
    "13,738",
    "17,121",
    "62,063",
    "597",
    "197k",
    "197,000",
    "254k",
    "6,456",
    "8,216",
    "11,298",
    "290,510",
    "847,322",
    "£452k",
    "£847k",
    "£291k–£847k",
    "£291,000 – £847,000",
    "£291k / £452k / £847k",
    "£291k - 847k (central ~452k)",
    "£452,000",
    "£847,000",
    "£29k–£254k",
    "£67k–£112k",
    "197,757",
    "255,287",
    "453,044",
    "13,770",
    "17,154",
    "62,118",
    "599",
    "197k",
    "197,000",
    "255k",
    "6,472",
    "8,237",
    "11,326",
    "291,243",
    "849,458",
    "£453k",
    "£849k",
    "£291k–£849k",
    "£291,000 – £849,000",
    "£291k / £453k / £849k",
    "£291k - 849k (central ~453k)",
    "£453,000",
    "£849,000",
    "£29k–£255k",
    "£67k–£113k",
    "198,181",
    "256,374",
    "454,555",
    "13,816",
    "17,206",
    "62,179",
    "601",
    "256,000",
    "6,494",
    "8,265",
    "11,364",
    "292,214",
    "852,291",
    "£455k",
    "£852k",
    "£292k–£852k",
    "£292,000 – £852,000",
    "£292k / £455k / £852k",
    "£292k - 852k (central ~455k)",
    "£455,000",
    "£852,000",
    "198,472",
    "257,218",
    "455,690",
    "13,853",
    "17,246",
    "62,226",
    "62,200",
    "603",
    "198k",
    "198,000",
    "293k",
    "854k",
    "456k",
    "293,000",
    "456,000",
    "854,000",
    "292,944",
    "854,419",
    "6,510",
    "8,285",
    "11,392",
    "£456k",
    "£293k",
    "£854k",
    "£293k–£854k",
    "£293k - 854k (central ~456k)",
    "£293k / £456k / £854k",
    "£29k–£256k",
    "£68k–£113k",
    "8,285 hours",
    "198,941",
    "258,459",
    "457,400",
    "13,892",
    "17,286",
    "62,292",
    "62,300",
    "606",
    "199k",
    "199,000",
    "294k",
    "858k",
    "457k",
    "294,000",
    "457,000",
    "858,000",
    "294,043",
    "857,625",
    "6,534",
    "8,316",
    "11,435",
    "£457k",
    "£294k",
    "£858k",
    "£294k–£858k",
    "£294k - 858k (central ~457k)",
    "£294k / £457k / £858k",
    "£29k–£257k",
    "8,316 hours",
    "199,582",
    "259,599",
    "459,181",
    "13,927",
    "17,323",
    "62,357",
    "608",
    "199k",
    "199,000",
    # 260k is a live 10-30% fraction of the high band.
    "295k",
    "861k",
    "459k",
    "295,000",
    "861,000",
    "459,000",
    "295,188",
    "860,964",
    "£295k",
    "£861k",
    "£459k",
    "£295k–£861k",
    "£295k - 861k (central ~459k)",
    "£295k / £459k / £861k",
    "200,222",
    "260,576",
    "460,798",
    "62,420",
    "296,227",
    "863,996",
    "6,583",
    "8,378",
    "11,520",
    "200,255",
    "260,601",
    "460,856",
    "62,430",
    "62,400",
    "17,366",
    "610",
    "13,964",
    "£259k",
    # 200k is also a legitimate unrelated valuation band (£100k–£200k).
    "200,000",
    "296k",
    "864k",
    "461k",
    "296,000",
    "864,000",
    "461,000",
    "296,265",
    "864,105",
    "6,584",
    "8,379",
    "11,521",
    "£296k",
    "£864k",
    "£461k",
    "£296k–£864k",
    "£296k - 864k (central ~461k)",
    "£296k / £461k / £864k",
    "200,720",
    "261,530",
    "462,250",
    "62,490",
    "297,161",
    "866,719",
    "6,604",
    "8,405",
    "11,556",
    "200,617",
    "261,556",
    "462,173",
    "62,492",
    "62,500",
    "17,402",
    "612",
    "13,998",
    "1.30 : 1",
    # 262k is a live 10-30% fraction of the high band.
    "260k",
    "297k",
    "867k",
    "462k",
    "297,000",
    "867,000",
    "462,000",
    "297,111",
    "866,574",
    "6,602",
    "8,403",
    "11,554",
    "£297k",
    "£867k",
    "£462k",
    "£297k–£867k",
    "£297k - 867k (central ~462k)",
    "£297k / £462k / £867k",
    "£30k–£260k",
    "£69k–£115k",
    "1,800",
    "201,160",
    "262,964",
    "464,124",
    "17,477",
    "14,047",
    "62,568",
    "298,365",
    "870,232",
    "6,630",
    "8,439",
    "11,603",
    "201,199",
    "263,031",
    "464,230",
    "62,576",
    "17,481",
    "614",
    "14,051",
    "263k",
    "298k",
    "870k",
    "464k",
    "298,000",
    "870,000",
    "464,000",
    "298,434",
    "870,431",
    "6,632",
    "8,441",
    "11,606",
    "261k",
    "1,804",
    "201,447",
    "263,740",
    "465,187",
    "62,635",
    "17,523",
    "615",
    "14,085",
    "6,646",
    "8,458",
    "11,630",
    "299,049",
    "872,226",
    "£299k - 872k (central ~465k)",
    "1,807",
    "203,048",
    "203,000",
    "203k",
    "267,490",
    "£473,000",
    "470,538",
    "14,218",
    "622",
    "17,715",
    "62,848",
    "1,823",
    "302,000",
    "882,000",
    "471,000",
    "302,489",
    "882,259",
    "6,722",
    "8,555",
    "11,763",
    "302k",
    "471k",
    "882k",
    "£302k–£882k",
    "£302k - 882k (central ~471k)",
    "£302k / £471k / £882k",
    "£30k–£265k",
    "£70k–£117k",
    "203,824",
    "268,969",
    "472,793",
    "62,917",
    "14,272",
    "17,770",
    "6,754",
    "8,596",
    "11,820",
    "303,938",
    "886,487",
    "886,000",
    "886k",
    "£886k",
    "£304k–£886k",
    "£304k - 886k (central ~473k)",
    "£304k / £473k / £886k",
    "203,822",
    "204,000",
    "204k",
    # "269k" is now the live 30% fraction, not a superseded figure.
    "269,088",
    "472,910",
    "473,000",
    "14,278",
    "624",
    "17,776",
    "62,942",
    "62,900",
    "1,827",
    "304,000",
    "887,000",
    "304,014",
    "886,706",
    "6,756",
    "8,598",
    "11,823",
    "304k",
    "473k",
    "887k",
    "£304k–£887k",
    "£304k - 887k (central ~473k)",
    "£304k / £473k / £887k",
    "£30k–£266k",
    "£70k–£118k",
    "204,588",
    "270,564",
    "475,152",
    "14,358",
    "17,863",
    "63,010",
    "305,455",
    "890,910",
    "6,788",
    "8,639",
    "11,879",
    "305k",
    "£305k - 891k (central ~475k)",
    "204,661",
    "205,000",
    "205k",
    "270,696",
    "475,357",
    "475k",
    "14,362",
    "17,867",
    "63,014",
    "63,000",
    "305,587",
    "891,294",
    "6,791",
    "8,643",
    "11,884",
    "306k",
    "£306k–£891k",
    "£306k - 891k (central ~475k)",
    "£306k / £475k / £891k",
    "205,663",
    "272,508",
    "478,171",
    "14,410",
    "17,916",
    "307,396",
    "896,571",
    "6,831",
    "8,694",
    "11,954",
    "205,590",
    "272,677",
    # 273k was live at W4-8 and is superseded again in W4-9.
    "478,267",
    "14,417",
    "630",
    "17,923",
    "63,109",
    "63,100",
    "307,457",
    "896,751",
    "£307k - 897k (central ~478k)",
    "£307k / £478k / £897k",
    "206,253",
    "274,128",
    "480,381",
    "206,000",
    "206k",
    # 274k is a live current fraction (30% of the high band).
    "14,465",
    "633",
    "17,972",
    "63,217",
    "63,200",
    "308,816",
    "900,714",
    "6,863",
    "8,734",
    "12,010",
    "309,000",
    "480,000",
    "901,000",
    "£309k - 901k (central ~480k)",
    "£309k / £480k / £901k",
    "309k",
    "901k",
    "480k",
    "206,968",
    "275,857",
    "482,825",
    "18,068",
    "14,534",
    "310,388",
    "905,297",
    "206,873",
    "275,749",
    "482,622",
    "14,529",
    "18,061",
    "63,316",
    "310,257",
    "904,916",
    "6,895",
    "8,775",
    "12,066",
    "£270k",
    "206,965",
    "275,894",
    "482,859",
    "63,327",
    "310,409",
    "905,361",
    "8,779",
    "12,071",
    "206,970",
    "275,912",
    "482,882",
    "18,070",
    "14,536",
    "310,424",
    "905,404",
    "6,898",
    "12,072",
    "206,981",
    "275,931",
    "482,912",
    "18,071",
    "14,537",
    "63,337",
    "1,852",
    "636",
    # 207,000 and 207k are live current production roundings.
    # They remain here only as historical context, not active matches.
    # 276k is live again at W4-11; 275k is superseded.
    "6,899",
    "8,780",
    "12,073",
    "310,443",
    "905,460",
    "310,000",
    "905,000",
    "483,000",
    "£310k - 905k",
    "£310k / £483k / £905k",
    "310k",
    "905k",
    "483k",
    "£31k–£272k",
    "£72k–£120k",
    "207,487",
    "207,000",
    "207k",
    "277,460",
    # 277k is live again at W4-12 as the 30% band.
    "484,947",
    "14,599",
    "18,160",
    "639",
    "63,415",
    "63,400",
    "6,928",
    "8,817",
    "12,124",
    "311,752",
    "909,276",
    "312,000",
    "485,000",
    "909,000",
    "£312k - 909k (central ~485k)",
    "£312k / £485k / £909k",
    "312k",
    "909k",
    "485k",
    "£312k–£909k",
    "£31k–£273k",
    "£72k–£121k",
    "1,858",
    # 1.35 is the live test-to-production ratio.
    "273k",
    "207,900",
    "279,103",
    "487,003",
    "14,655",
    "18,241",
    "63,507",
    "6,957",
    "8,855",
    "12,175",
    "313,073",
    "913,131",
    "£313k - 913k (central ~487k)",
    "£313k / £487k / £913k",
    "913k",
    "£313k–£913k",
    "207,935",
    "279,298",
    "487,233",
    "14,663",
    "18,249",
    "642",
    "63,519",
    "63,500",
    "6,960",
    "8,859",
    "12,181",
    "313,221",
    "913,562",
    "313,000",
    "487,000",
    "914,000",
    "£313k",
    "£487k",
    "£914k",
    "313k",
    "914k",
    "487k",
    "1.34 : 1",
    "1,864",
    "279k",
    "£313k - 914k (central ~487k)",
    "£313k–£914k",
    "208,309",
    "280,213",
    "488,522",
    "14,702",
    "18,314",
    "646",
    "63,619",
    "63,600",
    "6,979",
    "8,882",
    "12,213",
    "314,050",
    "915,979",
    "314,000",
    "489,000",
    "916,000",
    "£314k",
    "£489k",
    "£916k",
    "314k",
    "489k",
    "916k",
    "208k",
    "208,000",
    "280k",
    "1,872",
    "275k",
    "£314k - 916k (central ~489k)",
    "£314k–£916k",
    "208,742",
    "281,260",
    "490,002",
    "14,739",
    "18,368",
    "63,704",
    "7,000",
    "8,909",
    "12,250",
    "315,001",
    "918,754",
    "208,750",
    "281,385",
    "490,135",
    "14,740",
    "18,369",
    "650",
    "63,732",
    "7,002",
    "8,912",
    "12,253",
    "315,087",
    "919,003",
    "315,000",
    "490,000",
    "919,000",
    "£315k - 919k (central ~490k)",
    "£315k / £490k / £919k",
    "£315k",
    "£490k",
    "£919k",
    "315k",
    "490k",
    "919k",
    "£315k–£919k",
    "209,170",
    "282,434",
    "491,604",
    "14,781",
    "18,411",
    "63,805",
    "1,888",
    "7,023",
    "8,938",
    "12,290",
    "316,031",
    "921,758",
    "282k",
    # W4-14 supersedes the W4-13 figures.
    "209,201",
    "282,543",
    "491,744",
    "18,416",
    "14,786",
    "654",
    "63,823",
    "1,889",
    "7,025",
    "8,941",
    "12,294",
    "316,121",
    "922,020",
    "316,000",
    "922,000",
    "£316k",
    "£922k",
    "£492k",
    "£316k–£922k",
    "£316k - 922k (central ~492k)",
    "£316k / £492k / £922k",
    "~£492,000",
    "~£492k",
    "£73k–£122k",
    # W5-1 supersedes the W4-14 figures; 284k is live again.
    "209,423",
    "283,434",
    "492,857",
    "18,461",
    "14,830",
    "63,861",
    "7,041",
    "8,961",
    "12,321",
    "316,837",
    "924,107",
    "924,000",
    "£924k",
    "£317k–£924k",
    "£317k - 924k (central ~493k)",
    "£317k / £493k / £924k",
    "283k",
    # Audio Refinery standalone SELECT ALL and Clear Logs fix supersedes W5-1.
    "209,462",
    "283,713",
    "493,175",
    "18,466",
    "63,899",
    "209k",
    "209,000",
    "493,000",
    "493k",
    "£493k",
    "925k",
    "925,000",
    "£925k",
    "£317k / £493k / £925k",
    "£317k–£925k",
    "£317k - 925k (central ~493k)",
)


def _quotes_figure(text: str, figure: str) -> bool:
    """Return whether *figure* stands alone, not inside a larger number."""
    pattern = rf"(?<![\d,]){re.escape(figure)}(?![\d,])"
    return re.search(pattern, text) is not None


#: Sale sources that must each quote the live commit count.
_COMMIT_COUNT_SOURCES = (
    "AudioSuite-Pro_Metrics_Sheet.md",
    "AudioSuite-Pro_Valuation_Report.md",
    "Term_Sheet.md",
    "README.md",
)


def _slide_texts(prs: Presentation) -> list[str]:
    """Return every text frame's text for each slide, in order."""
    texts: list[str] = []
    for slide in prs.slides:
        parts: list[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip():
                parts.append(shape.text_frame.text)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    parts.extend(cell.text for cell in row.cells)
        texts.append("\n".join(parts))
    return texts


def test_build_deck_has_fifteen_slides_and_cover_metrics() -> None:
    prs = gen.build_deck()
    assert len(prs.slides) == 15
    assert prs.slide_width == gen.SLIDE_W
    assert prs.slide_height == gen.SLIDE_H
    texts = _slide_texts(prs)
    assert "AudioSuite-Pro" in texts[0]
    assert "33-tool audio workbench" in texts[0]
    assert "33\ndesktop tools\none registry, one CLI, one driver" in texts[1]
    assert (
        f"{gen.TEST_COUNT}\nautomated tests\nacross {gen.TEST_MODULES} test modules"
        in texts[1]
    )
    assert f"{gen.GUIDES}\nuser guides" in texts[1]
    assert "What is inside - 33 tools by family" in texts[3]


def test_undo_callouts_are_preserved() -> None:
    texts = _slide_texts(gen.build_deck())
    assert "Convert  .  Undo" in texts[0]
    assert "UNDO" in texts[2]
    assert "UTIL (20 tools), UNDO (Undo Tag Edits alone) and SETTINGS" in texts[2]
    assert "Undo & recovery" in texts[3]
    assert (
        "Undo & recovery\n1\nUndo Tag Edits: automatic run snapshots, preview, "
        "restore, CLI" in texts[3]
    )
    assert "Undo Tag Edits: every saved run is a previewable snapshot" in texts[4]
    assert "including Undo Tag Edits" in texts[6]
    assert "Undo snapshots and the run report are inherited too" in texts[7]
    assert "previews and restores a saved run from the UNDO tab" in texts[7]


def test_documentation_counts_and_markdown_figure() -> None:
    texts = _slide_texts(gen.build_deck())
    assert f"{gen.GUIDES} user guides" in texts[6]
    assert f"Two changelogs and {gen.DECISION_RECORDS} decision records" in texts[6]
    assert f"{gen.PLAN_RECORDS} PLAN records and {gen.AUDIT_RECORDS} audits" in texts[6]
    assert f"{gen.MARKDOWN_LINES} lines of Markdown across the tree." in texts[6]


def test_divider_has_no_footer_and_other_slides_do() -> None:
    prs = gen.build_deck()
    for number, slide in enumerate(prs.slides, start=1):
        footer_present = any(
            shape.has_text_frame and shape.text_frame.text == gen.FOOTER_TEXT
            for shape in slide.shapes
        )
        if number in (1, 10):
            assert not footer_present
        else:
            assert footer_present


def test_main_writes_deck_to_requested_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "nested" / "buyer.pptx"
    assert gen.main(["--output", str(output)]) == 0
    assert output.exists()
    written = capsys.readouterr().out
    assert "[OK]" in written
    assert "15 slides" in written
    assert len(Presentation(output).slides) == 15


@dataclass(frozen=True)
class TreeFigures:
    """The measured tree counts the buyer deck and sale pack quote."""

    production_lines: int
    test_lines: int
    test_functions: int
    test_modules: int
    markdown_lines: int
    collected_tests: int
    deselected_tests: int = 0


@dataclass(frozen=True)
class ReplacementFigures:
    """Replacement-cost arithmetic derived from production and test lines."""

    total_lines: int
    hours_low: int
    hours_central: int
    hours_high: int
    cost_low: int
    cost_central: int
    cost_high: int


@dataclass(frozen=True)
class RepoFacts:
    """Tree facts the sale pack quotes outside the core line and test counts."""

    commits: int
    authors: int
    project_files: int
    plans: int
    audits: int
    docx_files: int
    guides: int
    tool_guides: int
    tools: int
    enrich_tools: int
    utility_tools: int
    utility_tab_tools: int
    refine_tools: int
    tool_categories: int
    driver_tools: int
    undo_history_entries: int
    launchers: int
    tracked_pyw: int
    package_shims: int
    packages: int
    cli_modules: int
    cli_commands: int
    cli_groups: int
    audio_formats: int
    windows_only_tools: int
    windows_only_ids: str
    portable_tools: int
    python_floor: str
    coverage_floor: int
    runtime_deps: int
    locked_packages: int
    runtime_extras: int
    workflows: int
    setuptools_min: str
    fpcalc_version: str
    discid_version: str
    lavc_version: str
    fpcalc_bytes: int
    discid_bytes: int
    slides: int
    version: str
    unreleased_version: str
    start_date: str
    head_date: str
    weeks: int


def _k(value: int) -> str:
    """Round to the nearest thousand and render the short ``k`` form."""
    return f"{round(value, -3) // 1000}k"


def _replacement_values(figures: TreeFigures) -> ReplacementFigures:
    """Derive the replacement-cost table from the live line counts."""
    total = figures.production_lines + figures.test_lines
    return ReplacementFigures(
        total_lines=total,
        hours_low=round(total / 70),
        hours_central=round(total / 55),
        hours_high=round(total / 40),
        cost_low=round(total * 45 / 70),
        cost_central=total,
        cost_high=round(total * 75 / 40),
    )


def _tracked_files() -> list[str]:
    """Return existing tracked or unignored new paths under the repository root."""
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return [
        line.strip()
        for line in result.stdout.splitlines()
        if line.strip() and (REPO_ROOT / line.strip()).is_file()
    ]


def _line_count(paths: list[str]) -> int:
    """Return the newline count (``wc -l``) across *paths*."""
    return sum((REPO_ROOT / path).read_bytes().count(b"\n") for path in paths)


def _collection_counts() -> tuple[int, int]:
    """Return the bare-``pytest`` collected and deselected counts for this tree.

    A child process reads the real config and marker deselection, so the
    figure stays the same when this test runs as part of a larger session or
    on its own.  Output goes to a file and the wait is bounded: a collection
    that wedges must fail with evidence, not hang the suite on a pipe.
    """
    environment = dict(os.environ)
    environment["PYTHONUTF8"] = "1"
    environment["PYTHONIOENCODING"] = "utf-8"
    environment.pop("PYTEST_CURRENT_TEST", None)
    with tempfile.TemporaryDirectory(prefix="deck_collect_") as scratch:
        log = Path(scratch) / "collect.log"
        with log.open("w", encoding="utf-8") as sink:
            try:
                result = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "pytest",
                        "--collect-only",
                        "-q",
                        "--no-cov",
                        "-p",
                        "no:cacheprovider",
                    ],
                    cwd=REPO_ROOT,
                    stdout=sink,
                    stderr=subprocess.STDOUT,
                    check=False,
                    env=environment,
                    timeout=300,
                )
            except subprocess.TimeoutExpired:
                pytest.fail("pytest collection did not finish within 300 s")
        output = log.read_text(encoding="utf-8", errors="replace")
    assert result.returncode == 0, (
        f"pytest collection failed ({result.returncode}):\n{output[-2000:]}"
    )
    match = re.search(r"(\d+)/(\d+) tests collected \((\d+) deselected\)", output)
    assert match is not None, (
        f"no collection summary in pytest output:\n{output[-1500:]}"
    )
    return int(match.group(2)), int(match.group(3))


def _measure_tree() -> TreeFigures:
    """Measure the current tree with the sale pack's counting definitions."""
    tracked = _tracked_files()
    python = [path for path in tracked if path.endswith(".py")]
    test_files = [
        path for path in python if path.startswith("tests/") or "/tests/" in path
    ]
    production_files = [path for path in python if path not in test_files]
    test_functions = sum(
        (REPO_ROOT / path)
        .read_text(encoding="utf-8", errors="replace")
        .count("def test_")
        for path in test_files
    )
    collected_tests, deselected_tests = _collection_counts()
    return TreeFigures(
        production_lines=_line_count(production_files),
        test_lines=_line_count(test_files),
        test_functions=test_functions,
        test_modules=len(test_files),
        markdown_lines=_line_count([path for path in tracked if path.endswith(".md")]),
        collected_tests=collected_tests,
        deselected_tests=deselected_tests,
    )


@pytest.fixture(scope="module")
def figures() -> TreeFigures:
    """Measure the live tree once for this module."""
    return _measure_tree()


def _expected_replacement_range(figures: TreeFigures) -> str:
    """Build the deck's rounded replacement-cost range from the line counts."""
    rep = _replacement_values(figures)
    return (
        f"£{_k(rep.cost_low)} - {_k(rep.cost_high)} (central ~{_k(rep.cost_central)})"
    )


@lru_cache(maxsize=1)
def _repo_facts() -> RepoFacts:
    """Measure the tree facts the sale pack quotes outside its line counts."""
    root = REPO_ROOT
    tracked = _tracked_files()
    pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    project = pyproject["project"]
    version = str(project["version"])
    major, minor, _patch = (int(part) for part in version.split("."))
    requires = re.search(r"(\d+\.\d+)", str(project["requires-python"]))
    assert requires is not None
    build_requires = " ".join(
        str(item) for item in pyproject["build-system"]["requires"]
    )
    setuptools = re.search(r"setuptools>=(\d+)", build_requires)
    assert setuptools is not None
    optional = project.get("optional-dependencies", {})
    runtime_extras = sum(1 for name in optional if name != "dev")
    registry = get_registry()
    first_party = registry.first_party
    windows_ids = windows_only_tools()
    top_level_pyw = [
        path for path in tracked if "/" not in path and path.endswith(".pyw")
    ]
    all_pyw = [path for path in tracked if path.endswith(".pyw")]
    package_shims = [path for path in all_pyw if Path(path).name == "main.pyw"]
    packages = sum(
        1
        for path in root.iterdir()
        if path.is_dir() and (path / "__init__.py").is_file()
    )
    cli_modules = sum(1 for path in tracked if re.fullmatch(r"[^/]+/cli\.py", path))
    guide_paths = guide_builder.guide_sources()
    tool_guides = sum(
        1
        for path in guide_paths
        if "individual_programs" in path.parts
        and path.name != "Master_Driver_User_Guide.md"
    )
    provenance = (root / "packaging/licenses/PROVENANCE.md").read_text(encoding="utf-8")
    versions = re.search(
        r"^\| Version \| \*\*([\d.]+)\*\* \| \*\*([\d.]+)\*\* \|$",
        provenance,
        re.MULTILINE,
    )
    assert versions is not None
    lavc = re.search(r"Lavc ([\d.]+)", provenance)
    assert lavc is not None
    commit_dates = subprocess.run(
        ["git", "log", "--reverse", "--format=%cs", "HEAD"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout.splitlines()
    assert commit_dates
    start_date, head_date = commit_dates[0], commit_dates[-1]
    weeks = (date.fromisoformat(head_date) - date.fromisoformat(start_date)).days // 7
    authors = len(
        [
            line
            for line in subprocess.run(
                ["git", "shortlog", "-sne", "HEAD"],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            ).stdout.splitlines()
            if line.strip()
        ]
    )
    lock = (root / "uv.lock").read_text(encoding="utf-8")
    return RepoFacts(
        commits=_head_commit_count(),
        authors=authors,
        project_files=len(tracked),
        plans=sum(1 for path in tracked if re.fullmatch(r"PLAN_.*\.md", path)),
        audits=sum(1 for path in tracked if re.fullmatch(r"AUDIT_.*\.md", path)),
        docx_files=sum(1 for path in tracked if path.endswith(".docx")),
        guides=len(guide_paths),
        tool_guides=tool_guides,
        tools=len(first_party),
        enrich_tools=sum(1 for m in first_party if m.category == "enrich"),
        utility_tools=sum(1 for m in first_party if m.category == "utility"),
        utility_tab_tools=len(
            utility_tab_manifests(
                [m for m in first_party if m.category == "utility" and m.is_driver_tool]
            )
        ),
        refine_tools=sum(1 for m in first_party if m.category == "refinery"),
        tool_categories=len({m.category for m in first_party}),
        driver_tools=len(top_level_pyw) - len(first_party),
        undo_history_entries=undo_records._DEFAULT_MAX_ENTRIES,
        launchers=len(top_level_pyw),
        tracked_pyw=len(all_pyw),
        package_shims=len(package_shims),
        packages=packages,
        cli_modules=cli_modules,
        cli_commands=len(cli_app.cli.commands),
        cli_groups=sum(
            1
            for command in cli_app.cli.commands.values()
            if isinstance(command, click.Group)
        ),
        audio_formats=len(FORMAT_MATRIX),
        windows_only_tools=len(windows_ids),
        windows_only_ids=", ".join(windows_ids),
        portable_tools=len(first_party) - len(windows_ids),
        python_floor=requires.group(1),
        coverage_floor=int(pyproject["tool"]["coverage"]["report"]["fail_under"]),
        runtime_deps=len(project["dependencies"]),
        locked_packages=len(re.findall(r"^\[\[package\]\]", lock, re.MULTILINE)),
        runtime_extras=runtime_extras,
        workflows=sum(
            1
            for path in tracked
            if re.fullmatch(r"\.github/workflows/[^/]+\.ya?ml", path)
        ),
        setuptools_min=setuptools.group(1),
        fpcalc_version=versions.group(1),
        discid_version=versions.group(2),
        lavc_version=lavc.group(1),
        fpcalc_bytes=(root / "fpcalc.exe").stat().st_size,
        discid_bytes=(root / "discid.dll").stat().st_size,
        slides=len(gen.build_deck().slides),
        version=version,
        unreleased_version=f"{major}.{minor + 1}.0",
        start_date=start_date,
        head_date=head_date,
        weeks=weeks,
    )


@dataclass(frozen=True)
class FigureRule:
    """One regex family of quoted figures, checked on every occurrence."""

    name: str
    pattern: re.Pattern[str]
    expected: tuple[tuple[str, ...], ...]


def _figure_rule(
    name: str,
    pattern: str,
    *expected: str | tuple[str, ...],
) -> FigureRule:
    """Build a figure rule and assert its capture groups match its values."""
    allowed = tuple((item,) if isinstance(item, str) else item for item in expected)
    compiled = re.compile(pattern)
    assert compiled.groups == len(allowed), f"{name}: group count mismatch"
    return FigureRule(name=name, pattern=compiled, expected=allowed)


def _sale_figure_rules(figures: TreeFigures) -> list[FigureRule]:
    """Return the live figure rules for every metric quoted in the sale pack."""
    facts = _repo_facts()
    rep = _replacement_values(figures)
    prod = f"{figures.production_lines:,}"
    prod_round = f"{round(figures.production_lines, -3):,}"
    prod_k = _k(figures.production_lines)
    tests = f"{figures.test_lines:,}"
    total = f"{rep.total_lines:,}"
    functions = f"{figures.test_functions:,}"
    modules = f"{figures.test_modules:,}"
    collected = f"{figures.collected_tests:,}"
    markdown = f"{figures.markdown_lines:,}"
    ratio = f"{figures.test_lines / figures.production_lines:.2f}"
    hours = tuple(
        f"{value:,}" for value in (rep.hours_low, rep.hours_central, rep.hours_high)
    )
    costs = tuple(
        f"{value:,}" for value in (rep.cost_low, rep.cost_central, rep.cost_high)
    )
    low_k = _k(rep.cost_low)
    high_k = _k(rep.cost_high)
    centre_k = _k(rep.cost_central)
    low_rounded = f"{round(rep.cost_low, -3):,}"
    centre_rounded = f"{round(rep.cost_central, -3):,}"
    high_rounded = f"{round(rep.cost_high, -3):,}"
    ten_low = _k(int(round(rep.cost_low * 0.10, -3)))
    thirty_high = _k(int(round(rep.cost_high * 0.30, -3)))
    centre_15 = f"{int(rep.cost_central * 0.15) // 1000}k"
    centre_25 = f"{int(rep.cost_central * 0.25) // 1000}k"
    floor = str(facts.coverage_floor)
    head_day = date.fromisoformat(facts.head_date)
    human_head_date = f"{head_day.day} {head_day.strftime('%B %Y')}"
    return [
        _figure_rule(
            "production-lines",
            r"Production Python\s*\|\s*\*{0,2}(\d[\d,]*)\s+lines",
            prod,
        ),
        _figure_rule(
            "production-lines",
            r"(?<![\d,])\*{0,2}(\d[\d,]*)\*{0,2}\s+lines of production Python\b",
            (prod, prod_round),
        ),
        _figure_rule(
            "production-lines",
            r"(?<![\d,])\*{0,2}(\d[\d,]*)\*{0,2}"
            r"\s+lines of production\s+and test Python\b",
            total,
        ),
        _figure_rule(
            "production-k",
            r"(?<![\d,])(\d[\d,]*k)\s+lines of Python\b",
            prod_k,
        ),
        _figure_rule("production-round", r"·\s*(\d[\d,]*)\s+lines\s*·", prod_round),
        _figure_rule(
            "test-lines",
            r"Test Python\s*\|\s*\*{0,2}(\d[\d,]*)\s+lines",
            tests,
        ),
        _figure_rule(
            "test-lines",
            r"(?<![\d,])\*{0,2}(\d[\d,]*)\*{0,2}\s+lines of tests\b",
            tests,
        ),
        _figure_rule(
            "test-ratio",
            r"Test-to-production ratio\s*\|\s*\*{0,2}(\d+\.\d+)\s*:\s*1",
            ratio,
        ),
        _figure_rule(
            "total-lines",
            r"Total Python delivered \(prod \+ tests\) \| (\d[\d,]*) \| "
            r"(\d[\d,]*) \| (\d[\d,]*) \|",
            total,
            total,
            total,
        ),
        _figure_rule("total-lines", r"(?<![\d,])(\d[\d,]*)\s+LOC ÷", total),
        _figure_rule(
            "test-functions",
            r"Test functions\s*\|\s*\*{0,2}(\d[\d,]*)\*{0,2}",
            functions,
        ),
        _figure_rule(
            "test-functions",
            r"(?<![\d,])\*{0,2}(\d[\d,]*)\*{0,2}\s+functions\b",
            functions,
        ),
        _figure_rule(
            "test-modules",
            r"Test modules\s*\|\s*\*{0,2}(\d[\d,]*)\*{0,2}",
            modules,
        ),
        _figure_rule(
            "test-modules",
            r"(?<![\d,])\*{0,2}(\d[\d,]*)\*{0,2}\s+test files\b",
            modules,
        ),
        _figure_rule(
            "collected-tests",
            r"Tests collected by `pytest`\s*\|\s*\*{0,2}(\d[\d,]*)",
            collected,
        ),
        _figure_rule(
            "test-counts",
            r"(?<![\d,])\*{0,2}(\d[\d,]*)\*{0,2}\s+(?:automated\s+)?tests\b",
            (collected, functions),
        ),
        _figure_rule(
            "test-count-hyphen",
            r"(?<![\d,])(\d[\d,]*)-test\b",
            collected,
        ),
        _figure_rule(
            "coverage-floor",
            r"Coverage floor\s*\|\s*\*{0,2}(\d+)%",
            floor,
        ),
        _figure_rule(
            "coverage-floor",
            r"(?<![\d.])(\d+)% coverage floor\b",
            floor,
        ),
        _figure_rule("coverage-floor", r"coverage ≥ (\d+)%", floor),
        _figure_rule(
            "markdown-lines",
            r"Markdown documentation\s*\|\s*\*{0,2}(\d[\d,]*)\s+lines",
            markdown,
        ),
        _figure_rule(
            "markdown-lines",
            r"(?<![\d,])\*{0,2}(\d[\d,]*)\*{0,2}\s+lines of Markdown\b",
            markdown,
        ),
        _figure_rule(
            "project-files",
            r"Project files\s*\|\s*\*{0,2}(\d[\d,]*)\*{0,2}",
            f"{facts.project_files:,}",
        ),
        _figure_rule("plan-records", r"(\d+)\s+PLAN\b", str(facts.plans)),
        _figure_rule("audit-records", r"(\d+)\s+AUDIT\b", str(facts.audits)),
        _figure_rule(
            "decision-records",
            r"(\d+)\s+decision records\b",
            str(facts.plans + facts.audits),
        ),
        _figure_rule(
            "docx-files",
            r"\((\d+)\s+tracked `\*\.docx` in total\)",
            str(facts.docx_files),
        ),
        _figure_rule(
            "user-guides",
            r"Markdown-rendered user guides\s*\|\s*\*{0,2}(\d[\d,]*)\*{0,2}",
            str(facts.guides),
        ),
        _figure_rule(
            "user-guides",
            r"(?<![\d,])\*{0,2}(\d[\d,]*)\*{0,2}"
            r"\s+Markdown-rendered user guides\b",
            str(facts.guides),
        ),
        _figure_rule(
            "user-guides",
            r"(?<![\d,])\*{0,2}(\d[\d,]*)\*{0,2}\s+(?:user\s+)?guides\b",
            str(facts.guides),
        ),
        _figure_rule("tool-guides", r"(\d+)\s+tool guides\b", str(facts.tool_guides)),
        _figure_rule("slides", r"(\d+)\s+slides\b", str(facts.slides)),
        _figure_rule("commits", r"(\d[\d,]*)\s+commits\b", f"{facts.commits:,}"),
        _figure_rule(
            "commit-span",
            r"(\d{4}-\d{2}-\d{2}) → (\d{4}-\d{2}-\d{2})",
            facts.start_date,
            facts.head_date,
        ),
        _figure_rule(
            "commit-span",
            r"from (\d{4}-\d{2}-\d{2}) to (\d{4}-\d{2}-\d{2})",
            facts.start_date,
            facts.head_date,
        ),
        _figure_rule(
            "measured-date",
            r"repository on\s+(\d{1,2} \w+ \d{4})",
            human_head_date,
        ),
        _figure_rule(
            "measured-date",
            r"Detail at (\d{1,2} \w+ \d{4})",
            human_head_date,
        ),
        _figure_rule(
            "measured-date",
            r"repository on\s+(\d{4}-\d{2}-\d{2})",
            facts.head_date,
        ),
        _figure_rule(
            "measured-date",
            r"measured (\d{4}-\d{2}-\d{2})",
            facts.head_date,
        ),
        _figure_rule(
            "revised-date",
            r"revised (\d{1,2}) (\w+)\s+(\d{4})",
            str(head_day.day),
            head_day.strftime("%B"),
            str(head_day.year),
        ),
        _figure_rule(
            "undo-history",
            r"the last (\d+) runs kept\b",
            str(facts.undo_history_entries),
        ),
        _figure_rule(
            "history-weeks",
            r"(\d+)-week history\b",
            str(facts.weeks),
        ),
        _figure_rule(
            "authors",
            r"Authors\s*\|\s*\*{0,2}(\d+)\*{0,2}",
            str(facts.authors),
        ),
        _figure_rule(
            "tools",
            r"First-party desktop tools\s*\|\s*\*{0,2}(\d+)\*{0,2}",
            str(facts.tools),
        ),
        _figure_rule(
            "tool-categories",
            r"Tool categories\s*\|\s*(\d+) \+ (\d+) driver\b",
            str(facts.tool_categories),
            str(facts.driver_tools),
        ),
        _figure_rule(
            "tools",
            r"(?<![\d,])\*{0,2}(\d+)\*{0,2}\s+"
            r"(?:(?:first-party|desktop|GUI)\s+)*tools\b",
            str(facts.tools),
        ),
        _figure_rule("tools", r"(?<![\d,])(\d+)-tool\b", str(facts.tools)),
        _figure_rule("tools", r"tour of (\d+) windows\b", str(facts.tools)),
        _figure_rule("enrich-tools", r"ENRICH\s+(\d+)\b", str(facts.enrich_tools)),
        _figure_rule(
            "enrich-tools",
            r"(\d+)\s+ENRICH tools\b",
            str(facts.enrich_tools),
        ),
        _figure_rule(
            "refinery-tools",
            r"REFINE\s+(\d+)\b",
            str(facts.refine_tools),
        ),
        _figure_rule(
            "utility-tools",
            r"UTIL (\d+) \(UTIL tab (\d+);",
            str(facts.utility_tools),
            str(facts.utility_tab_tools),
        ),
        _figure_rule(
            "utility-tool-tab",
            r"UTIL (\d+), UNDO\b",
            str(facts.utility_tab_tools),
        ),
        _figure_rule(
            "launchers",
            r"Windows launchers\s*\|\s*\*{0,2}(\d[\d,]*)\*{0,2}",
            str(facts.launchers),
        ),
        _figure_rule(
            "launchers",
            r"(?<![\d,])\*{0,2}(\d[\d,]*)\*{0,2}\s+Windows launchers\b",
            str(facts.launchers),
        ),
        _figure_rule(
            "launchers",
            r"(?<![\d,])(\d+)\s+launchers\b",
            str(facts.launchers),
        ),
        _figure_rule(
            "tool-launchers",
            r"(\d+)\s+tool launchers\b",
            str(facts.tools),
        ),
        _figure_rule(
            "pyw-files",
            r"top-level `\*\.pyw` \((\d+) tracked: (\d+) package shims, plugin\)",
            str(facts.tracked_pyw),
            str(facts.package_shims),
        ),
        _figure_rule(
            "python-packages",
            r"Python packages\s*\|\s*\*{0,2}(\d+)\*{0,2}",
            str(facts.packages),
        ),
        _figure_rule(
            "cli-modules",
            r"Tools with a CLI command\s*\|\s*\*{0,2}(\d+)\*{0,2}",
            str(facts.cli_modules),
        ),
        _figure_rule(
            "cli-modules",
            r"CLI modules\s*\|\s*\*{0,2}(\d+)\*{0,2}",
            str(facts.cli_modules),
        ),
        _figure_rule(
            "cli-modules",
            r"(?<![\d,])\*{0,2}(\d+)\*{0,2}\s+CLI modules\b",
            str(facts.cli_modules),
        ),
        _figure_rule(
            "cli-modules",
            r"(\d+)\s+tool commands\b",
            str(facts.cli_modules),
        ),
        _figure_rule(
            "cli-commands",
            r"Top-level CLI commands\s*\|\s*\*{0,2}(\d+)\*{0,2}",
            str(facts.cli_commands),
        ),
        _figure_rule("cli-commands", r"(\d+)-command\b", str(facts.cli_commands)),
        _figure_rule(
            "cli-groups",
            r"CLI command groups\s*\|\s*\*{0,2}(\d+)\*{0,2}",
            str(facts.cli_groups),
        ),
        _figure_rule("cli-groups", r"the (\d+) groups\b", str(facts.cli_groups)),
        _figure_rule(
            "audio-formats",
            r"Audio formats in the matrix\s*\|\s*\*{0,2}(\d+)\*{0,2}",
            str(facts.audio_formats),
        ),
        _figure_rule(
            "windows-only-tools",
            r"\*{0,2}(\d+)\*{0,2}\s+Windows-only tool \(`([^`]+)`\)",
            str(facts.windows_only_tools),
            facts.windows_only_ids,
        ),
        _figure_rule(
            "portable-tools",
            r"\*{0,2}(\d+)\*{0,2}\s+with a portable core\b",
            str(facts.portable_tools),
        ),
        _figure_rule(
            "portable-tools",
            r"(\d+) of (\d+) tools\b",
            str(facts.portable_tools),
            str(facts.tools),
        ),
        _figure_rule(
            "python-floor",
            r"Python floor\s*\|\s*\*{0,2}(\d+\.\d+)\*{0,2}",
            facts.python_floor,
        ),
        _figure_rule(
            "runtime-dependencies",
            r"Declared runtime dependencies\s*\|\s*\*{0,2}(\d+)\*{0,2}",
            str(facts.runtime_deps),
        ),
        _figure_rule(
            "runtime-dependencies",
            r"Runtime dependencies\s*\|\s*\*{0,2}(\d+)\*{0,2}",
            str(facts.runtime_deps),
        ),
        _figure_rule(
            "locked-packages",
            r"Locked packages\s*\|\s*\*{0,2}(\d+)\*{0,2}",
            str(facts.locked_packages),
        ),
        _figure_rule(
            "runtime-extras",
            r"\*{0,2}(\d+)\*{0,2}\s+runtime\s+\(",
            str(facts.runtime_extras),
        ),
        _figure_rule(
            "setuptools-floor",
            r"setuptools ≥ (\d+)",
            facts.setuptools_min,
        ),
        _figure_rule("workflows", r"(\d+)\s+workflows\b", str(facts.workflows)),
        _figure_rule(
            "fpcalc-binary",
            r"`fpcalc\.exe`[^\n]*?\|\s*\*\*([\d.]+)\*\*[^\n]*?"
            r"Committed \((\d[\d,]*) bytes\)",
            facts.fpcalc_version,
            f"{facts.fpcalc_bytes:,}",
        ),
        _figure_rule(
            "discid-binary",
            r"`discid\.dll`[^\n]*?\|\s*\*\*([\d.]+)\*\*[^\n]*?"
            r"Committed \((\d[\d,]*) bytes\)",
            facts.discid_version,
            f"{facts.discid_bytes:,}",
        ),
        _figure_rule("lavc-version", r"Lavc ([\d.]+)", facts.lavc_version),
        _figure_rule(
            "chromaprint-version",
            r"Chromaprint (\d+\.\d+\.\d+)",
            facts.fpcalc_version,
        ),
        _figure_rule(
            "libdiscid-version",
            r"libdiscid (\d+\.\d+\.\d+)",
            facts.discid_version,
        ),
        _figure_rule(
            "fpcalc-size",
            r"`fpcalc\.exe` \(~(\d+) MB\)",
            str(round(facts.fpcalc_bytes / 1_000_000)),
        ),
        _figure_rule(
            "version",
            r"at (?:released )?version `([\d.]+)`",
            facts.version,
        ),
        _figure_rule(
            "version",
            r"against `([\d.]+)` plus the unreleased",
            facts.version,
        ),
        _figure_rule(
            "unreleased-version",
            r"unreleased `([\d.]+)`",
            facts.unreleased_version,
        ),
        _figure_rule(
            "replacement-hours",
            r"Engineering hours\s*\|\s*(\d[\d,]*)\s*\|\s*(\d[\d,]*)\s*\| "
            r"(\d[\d,]*)\s*\|",
            *hours,
        ),
        _figure_rule(
            "replacement-hours",
            r"LOC ÷ 70/55/40 LOC-per-hour = (\d[\d,]*) / (\d[\d,]*) /\s+"
            r"(\d[\d,]*) hours",
            *hours,
        ),
        _figure_rule(
            "replacement-hours",
            r"(\d[\d,]*) hours is roughly",
            hours[1],
        ),
        _figure_rule(
            "replacement-costs",
            r"\*\*Replacement cost\*\* \| \*\*~£(\d[\d,]*)\*\* \| "
            r"\*\*~£(\d[\d,]*)\*\* \| \*\*~£(\d[\d,]*)\*\* \|",
            *costs,
        ),
        _figure_rule(
            "replacement-costs",
            r"= £(\d[\d,]*) / £(\d[\d,]*) / £(\d[\d,]*)\. Rounded to",
            *costs,
        ),
        _figure_rule(
            "replacement-rounded",
            r"Rounded to\s+£(\d[\d,]*k) / £(\d[\d,]*k) / £(\d[\d,]*k)\.",
            low_k,
            centre_k,
            high_k,
        ),
        _figure_rule(
            "replacement-range",
            r"What would it cost to rebuild\? \| \*\*£(\d[\d,]*) – £(\d[\d,]*)\*\*, "
            r"central estimate \*\*~£(\d[\d,]*)\*\* \|",
            low_rounded,
            high_rounded,
            centre_rounded,
        ),
        _figure_rule(
            "replacement-range",
            r"rebuild £(\d[\d,]*k)–£(\d[\d,]*k) \(central ~£(\d[\d,]*k)\)",
            low_k,
            high_k,
            centre_k,
        ),
        _figure_rule(
            "replacement-range",
            r"\*\*Rebuild cost:\*\* £(\d[\d,]*k)–£(\d[\d,]*k) "
            r"\(central ~£(\d[\d,]*k)\)",
            low_k,
            high_k,
            centre_k,
        ),
        _figure_rule(
            "replacement-range",
            r"rebuilding it is a £(\d[\d,]*k)–£(\d[\d,]*k) job",
            low_k,
            high_k,
        ),
        _figure_rule(
            "replacement-range",
            r"10–30% of £(\d[\d,]*k)–£(\d[\d,]*k)",
            low_k,
            high_k,
        ),
        _figure_rule(
            "replacement-range",
            r"a £(\d[\d,]*k) engineering asset",
            centre_k,
        ),
        _figure_rule(
            "replacement-fraction",
            r"is \*\*£(\d[\d,]*k)–£(\d[\d,]*k)\*\*; the centre of that "
            r"\(15–25% of the central estimate\) is\s+"
            r"\*\*£(\d[\d,]*k)–£(\d[\d,]*k)\*\*",
            ten_low,
            thirty_high,
            centre_15,
            centre_25,
        ),
        _figure_rule(
            "replacement-fraction",
            r"£(\d[\d,]*k)–£(\d[\d,]*k); 15–25% of the central estimate is "
            r"£(\d[\d,]*k)–£(\d[\d,]*k)\.",
            ten_low,
            thirty_high,
            centre_15,
            centre_25,
        ),
    ]


def _sale_figure_problems(
    figures: TreeFigures,
    sale_dir: Path,
    *,
    require_matches: bool = True,
) -> list[str]:
    """Check every quoted figure occurrence against live tree values."""
    rules = _sale_figure_rules(figures)
    texts = {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted(sale_dir.glob("*.md"))
    }
    problems: list[str] = []
    matched: set[int] = set()
    for filename, text in texts.items():
        for index, rule in enumerate(rules):
            for match in rule.pattern.finditer(text):
                matched.add(index)
                groups = match.groups()
                for found, allowed in zip(groups, rule.expected):
                    if found not in allowed:
                        expected = " or ".join(allowed)
                        problems.append(
                            f"{filename}: {rule.name} {found!r} != {expected!r}"
                        )
    if require_matches:
        for index, rule in enumerate(rules):
            if index not in matched:
                problems.append(
                    f"{rule.name}: no match for pattern {rule.pattern.pattern!r}"
                )
    return problems


def _test_outcome_problems(figures: TreeFigures, sale_dir: Path) -> list[str]:
    """Check live deselected counts and any quoted passed/skipped arithmetic."""
    texts = {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted(sale_dir.glob("*.md"))
    }
    passed: list[tuple[str, int]] = []
    skipped: list[tuple[str, int]] = []
    deselected: list[tuple[str, int]] = []
    for filename, text in texts.items():
        passed.extend(
            (filename, int(match.group(1).replace(",", "")))
            for match in re.finditer(r"(\d[\d,]*)\s+passed\b", text)
        )
        skipped.extend(
            (filename, int(match.group(1)))
            for match in re.finditer(r"(\d+)\s+skipped\b", text)
        )
        deselected.extend(
            (filename, int(match.group(1)))
            for match in re.finditer(r"(\d+)\s+deselected\b", text)
        )
    problems: list[str] = []
    for filename, value in deselected:
        if value != figures.deselected_tests:
            problems.append(
                f"{filename}: deselected tests {value} != {figures.deselected_tests}"
            )
    if not (passed or skipped):
        return problems
    skip_values = {value for _filename, value in skipped}
    if len(skip_values) != 1:
        problems.append(f"sale pack: inconsistent skipped counts {sorted(skip_values)}")
        return problems
    expected_passed = (
        figures.collected_tests - figures.deselected_tests - next(iter(skip_values))
    )
    for filename, value in passed:
        if value != expected_passed:
            problems.append(
                f"{filename}: passed tests {value:,} != {expected_passed:,} "
                "(collected - deselected - skipped)"
            )
    return problems


def _sale_requirements(figures: TreeFigures) -> dict[str, tuple[str, ...]]:
    """Return the derived strings each sale-pack Markdown source must contain."""
    rep = _replacement_values(figures)
    production = f"{figures.production_lines:,}"
    tests = f"{figures.test_lines:,}"
    total = f"{rep.total_lines:,}"
    functions = f"{figures.test_functions:,}"
    modules = f"{figures.test_modules:,}"
    collected = f"{figures.collected_tests:,}"
    markdown = f"{figures.markdown_lines:,}"
    ratio = f"{figures.test_lines / figures.production_lines:.2f} : 1"
    production_round = f"{round(figures.production_lines, -3):,}"
    production_short = _k(figures.production_lines)
    low_k = _k(rep.cost_low)
    high_k = _k(rep.cost_high)
    centre_k = _k(rep.cost_central)
    low_rounded = f"{round(rep.cost_low, -3):,}"
    centre_rounded = f"{round(rep.cost_central, -3):,}"
    high_rounded = f"{round(rep.cost_high, -3):,}"
    ten_low = _k(int(round(rep.cost_low * 0.10, -3)))
    thirty_high = _k(int(round(rep.cost_high * 0.30, -3)))
    return {
        "AudioSuite-Pro_Metrics_Sheet.md": (
            f"| Production Python | **{production} lines** |",
            f"| Test Python | **{tests} lines** |",
            f"| Test-to-production ratio | **{ratio}** |",
            f"| Test functions | **{functions}** |",
            f"| Test modules | **{modules}** |",
            f"| Tests collected by `pytest` | **{collected}** |",
            f"| Markdown documentation | **{markdown} lines** |",
        ),
        "AudioSuite-Pro_Valuation_Report.md": (
            f"| Production Python | {production} lines |",
            f"| Test Python | {tests} lines |",
            f"| Test functions | {functions} |",
            f"| Test modules | {modules} |",
            f"| Markdown documentation | {markdown} lines |",
            f"| Total Python delivered (prod + tests) | {total} | {total} | {total} |",
            f"| Engineering hours | {rep.hours_low:,} | {rep.hours_central:,} | "
            f"{rep.hours_high:,} |",
            f"| **Replacement cost** | **~£{rep.cost_low:,}** | "
            f"**~£{rep.cost_central:,}** | **~£{rep.cost_high:,}** |",
            f"**£{low_rounded} – £{high_rounded}**, central estimate "
            f"**~£{centre_rounded}**",
            f"{total} LOC ÷ 70/55/40 LOC-per-hour = {rep.hours_low:,} / "
            f"{rep.hours_central:,} /",
            f"{rep.hours_high:,} hours; × £45 / £55 / £75 = "
            f"£{rep.cost_low:,} / £{rep.cost_central:,} / £{rep.cost_high:,}. "
            "Rounded to",
            f"£{low_k} / £{centre_k} / £{high_k}.",
            f"£{ten_low}–£{thirty_high}",
            f"{rep.hours_central:,} hours",
            f"{collected} tests",
        ),
        "Term_Sheet.md": (
            f"**{production}** lines of production Python, **{tests}** lines of tests",
            f"**{collected}** tests",
            f"**{modules}** test files",
            f"**{markdown}** lines of Markdown",
        ),
        "Buyer_Outreach.md": (
            f"{production_round} lines of production Python with "
            f"{collected} automated tests",
            f"rebuild £{low_k}–£{high_k} (central ~£{centre_k})",
            f"{production_short} lines of Python,",
            f"{collected} tests",
        ),
        "Demo_Script.md": (
            f"suite with {collected}",
            f"{production_round} lines · {collected} tests",
        ),
        "README.md": (
            f"£{low_k}–£{high_k} (central ~£{centre_k}) — {total} lines of production",
        ),
    }


def _sale_pack_problems(
    figures: TreeFigures,
    sale_dir: Path,
    *,
    require_matches: bool = True,
) -> list[str]:
    """Return one problem per missing or stale figure in the sale sources."""
    problems: list[str] = []
    for name, tokens in _sale_requirements(figures).items():
        path = sale_dir / name
        if not path.is_file():
            problems.append(f"{name}: missing")
            continue
        text = path.read_text(encoding="utf-8")
        for token in tokens:
            if token not in text:
                problems.append(f"{name}: expected current figure {token!r}")
    for path in sorted(sale_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        for stale in SUPERSEDED_FIGURES:
            if _quotes_figure(text, stale):
                problems.append(f"{path.name}: superseded figure {stale!r}")
    problems.extend(
        _sale_figure_problems(figures, sale_dir, require_matches=require_matches)
    )
    problems.extend(_test_outcome_problems(figures, sale_dir))
    return problems


def _built_deck_problems(sale_dir: Path) -> list[str]:
    """Return differences between the built sale deck and the generator."""
    path = sale_dir / "AudioSuite-Pro_Buyer_Presentation.pptx"
    if not path.is_file():
        return ["AudioSuite-Pro_Buyer_Presentation.pptx: missing"]
    built = _slide_texts(Presentation(path))
    generated = _slide_texts(gen.build_deck())
    if built == generated:
        return []
    if len(built) != len(generated):
        return [
            f"AudioSuite-Pro_Buyer_Presentation.pptx: {len(built)} slides, "
            f"expected {len(generated)}"
        ]
    return [
        f"AudioSuite-Pro_Buyer_Presentation.pptx: slide {index} differs from the "
        "generator; rebuild with utilities/rebuild_sale_pdfs.py --only deck"
        for index, (old, new) in enumerate(zip(built, generated), start=1)
        if old != new
    ]


def test_generator_measured_figures_match_the_tree(figures: TreeFigures) -> None:
    """The deck constants and rendered figures agree with the live tree."""
    assert gen.PRODUCTION_K == _k(figures.production_lines)
    assert gen.PRODUCTION_ROUND == f"{round(figures.production_lines, -3):,}"
    assert gen.TEST_COUNT == f"{figures.collected_tests:,}"
    assert gen.TEST_MODULES == f"{figures.test_modules:,}"
    assert gen.MARKDOWN_LINES == f"{round(figures.markdown_lines, -2):,}"
    assert gen.MARKDOWN_LINES_EXACT == f"{figures.markdown_lines:,}"
    assert gen.TEST_K == _k(figures.test_lines)
    assert gen.REPLACEMENT_RANGE == _expected_replacement_range(figures)
    facts = _repo_facts()
    assert gen.GUIDES == facts.guides
    assert gen.PACKAGES == facts.packages
    assert gen.LOCKED_PACKAGES == facts.locked_packages
    assert gen.PLAN_RECORDS == facts.plans
    assert gen.AUDIT_RECORDS == facts.audits
    assert gen.DECISION_RECORDS == facts.plans + facts.audits
    texts = _slide_texts(gen.build_deck())
    assert f"{gen.TEST_K} lines of tests alongside" in texts[1]
    assert f"{facts.coverage_floor}%\ncoverage floor" in texts[5]
    deck_text = "\n".join(texts)
    stale = [
        figure for figure in SUPERSEDED_FIGURES if _quotes_figure(deck_text, figure)
    ]
    assert not stale, f"superseded figures in deck: {stale}"


def _head_commit_count() -> int:
    """Return git's commit count for HEAD."""
    result = subprocess.run(
        ["git", "rev-list", "--count", "HEAD"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return int(result.stdout.strip())


def _commit_count_problems(sale_dir: Path, commit_count: int) -> list[str]:
    """Return one problem per sale source whose commit counts disagree."""
    problems: list[str] = []
    expected = f"{commit_count:,}"
    for name in _COMMIT_COUNT_SOURCES:
        path = sale_dir / name
        if not path.is_file():
            problems.append(f"{name}: missing")
            continue
        text = path.read_text(encoding="utf-8")
        found = set(re.findall(r"(\d[\d,]*) commits", text))
        if found != {expected}:
            problems.append(f"{name}: commit count {sorted(found)} != {expected}")
    return problems


def test_commit_history_card_matches_head() -> None:
    """The deck's commit count and day span always match git HEAD."""
    count = _head_commit_count()
    facts = _repo_facts()
    days = (
        date.fromisoformat(facts.head_date) - date.fromisoformat(facts.start_date)
    ).days
    texts = _slide_texts(gen.build_deck())
    assert f"{count}\ncommits in {days} days" in texts[5]
    if SALE_DIR.is_dir():
        problems = _commit_count_problems(SALE_DIR, count)
        assert not problems, "stale commit count:\n  " + "\n  ".join(problems)


def test_commit_days_follows_git_history(monkeypatch: pytest.MonkeyPatch) -> None:
    """A later commit date moves the day span without a code edit."""
    monkeypatch.setattr(gen, "_git_output", lambda *args: "2026-12-01\n2026-12-31\n")
    assert gen._commit_days() == 30


def test_sale_pack_figures_match_the_tree(figures: TreeFigures) -> None:
    """When the ignored sale pack is present, every source carries the figures."""
    if not SALE_DIR.is_dir():
        return
    problems = _sale_pack_problems(figures, SALE_DIR)
    problems += _built_deck_problems(SALE_DIR)
    assert not problems, "the sale pack is stale:\n  " + "\n  ".join(problems)


def test_stale_sale_figures_are_reported(tmp_path: Path) -> None:
    """The sale check fails when a source keeps an old count."""
    figures = TreeFigures(
        production_lines=121_000,
        test_lines=80_000,
        test_functions=9_000,
        test_modules=250,
        markdown_lines=30_000,
        collected_tests=12_000,
    )
    sale = tmp_path / "sale"
    sale.mkdir()
    for name, tokens in _sale_requirements(figures).items():
        (sale / name).write_text("\n".join(tokens), encoding="utf-8")
    assert _sale_pack_problems(figures, sale, require_matches=False) == []
    sheet = sale / "AudioSuite-Pro_Metrics_Sheet.md"
    good = sheet.read_text(encoding="utf-8")
    stale = good.replace("**12,000**", "**11,999**")
    sheet.write_text(stale, encoding="utf-8")
    problems = _sale_pack_problems(figures, sale, require_matches=False)
    assert problems and "12,000" in problems[0]
    assert "AudioSuite-Pro_Metrics_Sheet.md" in problems[0]
    sheet.write_text(good, encoding="utf-8")
    facts = _repo_facts()
    sheet.write_text(good + f"\n{facts.tools - 1} tools\n", encoding="utf-8")
    problems = _sale_pack_problems(figures, sale, require_matches=False)
    assert any(
        "AudioSuite-Pro_Metrics_Sheet.md" in item and "tools" in item
        for item in problems
    )
    sheet.write_text(good, encoding="utf-8")
    readme = sale / "README.md"
    readme.write_text(
        readme.read_text(encoding="utf-8") + "\nEarlier: 15,633 tests\n",
        encoding="utf-8",
    )
    problems = _sale_pack_problems(figures, sale, require_matches=False)
    assert any("README.md" in item and "15,633" in item for item in problems)
    outcomes = tmp_path / "outcomes"
    outcomes.mkdir()
    sample = outcomes / "sample.md"
    counted = TreeFigures(
        production_lines=120_000,
        test_lines=80_000,
        test_functions=9_000,
        test_modules=250,
        markdown_lines=30_000,
        collected_tests=12_000,
        deselected_tests=35,
    )
    sample.write_text("35 deselected\n", encoding="utf-8")
    assert _test_outcome_problems(counted, outcomes) == []
    sample.write_text("34 deselected\n", encoding="utf-8")
    assert any(
        "deselected" in item for item in _test_outcome_problems(counted, outcomes)
    )
    sample.write_text("11,965 passed, 0 skipped, 35 deselected\n", encoding="utf-8")
    assert _test_outcome_problems(counted, outcomes) == []
    sample.write_text("11,933 passed, 2 skipped, 35 deselected\n", encoding="utf-8")
    assert _test_outcome_problems(counted, outcomes)
    count = _head_commit_count()
    for name in _COMMIT_COUNT_SOURCES:
        (sale / name).write_text(f"{count:,} commits\n", encoding="utf-8")
    assert _commit_count_problems(sale, count) == []
    (sale / "README.md").write_text(
        f"{count:,} commits\nEarlier: 865 commits\n", encoding="utf-8"
    )
    problems = _commit_count_problems(sale, count)
    assert any("README.md" in item and "865" in item for item in problems)


def _stale_figure(value: str, allowed: tuple[str, ...]) -> str | None:
    """Return a same-shape value outside *allowed* by changing one digit."""
    for index, char in enumerate(value):
        if not char.isdigit():
            continue
        for digit in "0123456789":
            if digit == char:
                continue
            candidate = value[:index] + digit + value[index + 1 :]
            if candidate not in allowed:
                return candidate
    if value in allowed and value + "x" not in allowed:
        return value + "x"
    return None


def test_every_sale_figure_rule_rejects_a_stale_value(
    figures: TreeFigures, tmp_path: Path
) -> None:
    """Mutate every captured real sale figure and expect each rule to fail."""
    if not SALE_DIR.is_dir():
        return
    rules = _sale_figure_rules(figures)
    texts = {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted(SALE_DIR.glob("*.md"))
    }
    single = tmp_path / "sale"
    single.mkdir()
    for rule in rules:
        matched = False
        for filename, text in texts.items():
            match = rule.pattern.search(text)
            if match is None:
                continue
            matched = True
            for group_index, allowed in enumerate(rule.expected, start=1):
                stale = _stale_figure(match.group(group_index), allowed)
                assert stale is not None, (rule.name, filename)
                mutated = (
                    text[: match.start(group_index)]
                    + stale
                    + text[match.end(group_index) :]
                )
                for old in single.glob("*.md"):
                    old.unlink()
                (single / filename).write_text(mutated, encoding="utf-8")
                problems = _sale_figure_problems(figures, single, require_matches=False)
                assert any(
                    rule.name in problem and stale in problem for problem in problems
                ), (rule.name, filename, stale, problems)
            break
        assert matched, rule.name
