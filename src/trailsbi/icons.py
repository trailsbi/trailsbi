# SPDX-License-Identifier: Apache-2.0
"""Inline SVG icons used by the generated page."""

import xml.etree.ElementTree as ET

from .brand import LOGO_SVG
from .report import pretty_visual

ICONS = {
    "db": "<ellipse cx='12' cy='6' rx='8' ry='3'/><path d='M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6'/><path d='M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6'/>",
    "file": "<path d='M14 3v4a1 1 0 0 0 1 1h4'/><path d='M17 21H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h7l5 5v11a2 2 0 0 1-2 2z'/><path d='M8.5 11.5h7v6h-7zM8.5 14.5h7M12 11.5v6'/>",
    "folder": "<path d='M5 4h4l3 3h7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z'/>",
    "web": "<circle cx='12' cy='12' r='9'/><path d='M3.6 9h16.8M3.6 15h16.8'/><path d='M11.5 3a17 17 0 0 0 0 18M12.5 3a17 17 0 0 1 0 18'/>",
    "cloud": "<path d='M7 19a4.5 4.5 0 0 1-.6-8.96A6 6 0 0 1 17.8 9.1 5 5 0 0 1 17 19z'/>",
    "manual": "<rect x='2' y='6' width='20' height='12' rx='2'/><path d='M6 10h.01M10 10h.01M14 10h.01M18 10h.01M6 14h.01M18 14h.01M9.5 14h5'/>",
    "script": "<path d='M7 8l-4 4 4 4M17 8l4 4-4 4M14 4l-4 16'/>",
    "query": "<path d='M4 12V6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-6'/><path d='M4 9.5h16M10 4v5.5'/><path d='M2 18h7M6 15l3 3-3 3'/>",
    "parameter": "<path d='M4 6h8M16 6h4M4 12h2M10 12h10M4 18h11M19 18h1'/><circle cx='14' cy='6' r='2'/><circle cx='8' cy='12' r='2'/><circle cx='17' cy='18' r='2'/>",
    "table": "<rect x='3' y='4' width='18' height='16' rx='2'/><path d='M3 9.5h18M3 14.75h18M9 4v16M15 4v16'/>",
    "calctable": "<path d='M13 20H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v6'/><path d='M3 9.5h18M9 4v16M3 14.75h10'/><path d='M16.6 22v-4.6a1.4 1.4 0 0 1 1.4-1.4h.8M15.6 18.6h2.6M19.6 18.4l3 3.6M22.6 18.4l-3 3.6'/>",
    "column": "<rect x='9' y='4' width='6' height='16' fill='currentColor' fill-opacity='.28' stroke='none'/><rect x='3' y='4' width='18' height='16' rx='2'/><path d='M3 9.5h18M9 4v16M15 4v16'/>",
    "calccolumn": "<path d='M5.5 20c1.6 0 2.2-1 2.5-2.6l1.5-10.8C9.8 5 10.4 4 12 4'/><path d='M5.5 10h6'/><path d='M13.5 11.5l6.5 8M20 11.5l-6.5 8'/>",
    "calcgroup": "<rect x='3' y='3' width='18' height='18' rx='2'/><path d='M12 6.5 7 9l5 2.5L17 9z'/><path d='M7 12.5l5 2.5 5-2.5M7 16l5 2.5 5-2.5'/>",
    "measure": "<rect x='5' y='3' width='14' height='18' rx='2'/><rect x='8' y='6' width='8' height='3' rx='.8'/><path d='M8.5 13h.01M12 13h.01M15.5 13h.01M8.5 17h.01M12 17h.01M15.5 17h.01'/>",
    "rmeasure": "<rect x='5' y='3' width='14' height='18' rx='2' stroke-dasharray='3 2.2'/><rect x='8' y='6' width='8' height='3' rx='.8'/><path d='M8.5 13h.01M12 13h.01M15.5 13h.01M8.5 17h.01M12 17h.01M15.5 17h.01'/>",
    "calcitem": "<path d='M12 4 4 8l8 4 8-4z' fill='currentColor' fill-opacity='.28'/><path d='M12 4 4 8l8 4 8-4z'/><path d='M4 12l8 4 8-4M4 16l8 4 8-4' stroke-opacity='.45'/>",
    "page": "<path d='M3 7a2 2 0 0 1 2-2h11l5 5v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z'/><path d='M16 5v3.5A1.5 1.5 0 0 0 17.5 10H21'/><path d='M7 12.5h5M7 15.5h8'/>",
    "allpages": "<path d='M6 10V8a2 2 0 0 1 2-2h9l4 4v4a2 2 0 0 1-2 2h-2'/><path d='M2 12a2 2 0 0 1 2-2h9l4 4v4a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2z'/><path d='M13 10v2.5A1.5 1.5 0 0 0 14.5 14H17'/><path d='M5.5 16.5h5'/>",
    "v_column": "<path d='M3 21h18'/><rect x='5' y='11' width='3.5' height='10' rx='.6'/><rect x='10.25' y='5' width='3.5' height='16' rx='.6'/><rect x='15.5' y='14' width='3.5' height='7' rx='.6'/>",
    "v_bar": "<path d='M3 3v18'/><rect x='3' y='5' width='10' height='3.5' rx='.6'/><rect x='3' y='10.25' width='16' height='3.5' rx='.6'/><rect x='3' y='15.5' width='7' height='3.5' rx='.6'/>",
    "v_line": "<path d='M3 3v18h18'/><path d='M6.5 15.5l4-5 3 3 6-7'/>",
    "v_area": "<path d='M3 3v18h18'/><path d='M6.5 18v-4.5l4-4 3 3 6-6V18z' fill='currentColor' fill-opacity='.25'/>",
    "v_combo": "<path d='M3 21h18'/><rect x='5' y='14' width='3' height='7' rx='.5'/><rect x='10.5' y='11' width='3' height='10' rx='.5'/><rect x='16' y='15' width='3' height='6' rx='.5'/><path d='M4 9l5-3 5 2 6-5'/>",
    "v_ribbon": "<path d='M3 21h18'/><path d='M4 17l5-3 6 2 5-6M4 12l5-5 6 5 5-2'/>",
    "v_waterfall": "<path d='M3 21h18'/><rect x='4' y='12' width='3.5' height='9' rx='.5'/><rect x='10.25' y='7' width='3.5' height='5' rx='.5'/><rect x='16.5' y='3' width='3.5' height='4' rx='.5'/>",
    "v_funnel": "<rect x='3' y='4' width='18' height='3' rx='1'/><rect x='6' y='9' width='12' height='3' rx='1'/><rect x='8.5' y='14' width='7' height='3' rx='1'/><rect x='10.5' y='19' width='3' height='2' rx='.5'/>",
    "v_pie": "<path d='M11 4a8.5 8.5 0 1 0 9 9h-9z'/><path d='M14 2.8A8.5 8.5 0 0 1 21.2 10H14z'/>",
    "v_donut": "<circle cx='12' cy='12' r='8.5'/><circle cx='12' cy='12' r='3.5'/><path d='M12 3.5v5M20.1 14.6l-4.8-1.5M6.2 18.2l3.4-3.6'/>",
    "v_scatter": "<path d='M3 3v18h18'/><circle cx='8' cy='15.5' r='1.4' fill='currentColor'/><circle cx='11' cy='10' r='1.4' fill='currentColor'/><circle cx='14.5' cy='13.5' r='1.4' fill='currentColor'/><circle cx='17.5' cy='6.5' r='1.4' fill='currentColor'/><circle cx='18.5' cy='11.5' r='1.4' fill='currentColor'/>",
    "v_map": "<path d='M3 7l6-3 6 3 6-3v13l-6 3-6-3-6 3z'/><path d='M9 4v13M15 7v13'/>",
    "v_card": "<rect x='2.5' y='5' width='19' height='14' rx='2'/><path d='M6.5 10l1.5-1.2v6.4M10.5 10a1.6 1.6 0 1 1 2.7 1.2l-2.7 4h3.2M16 8.8h3l-1.7 2.4a1.8 1.8 0 1 1-1.5 3.5'/>",
    "v_multicard": "<rect x='3' y='4' width='18' height='7' rx='1.5'/><rect x='3' y='13' width='18' height='7' rx='1.5'/><path d='M6 7.5h5M6 16.5h5M14.5 7.5h3M14.5 16.5h3'/>",
    "v_kpi": "<path d='M3 17l6-6 4 4 8-8'/><path d='M15 7h6v6'/>",
    "v_gauge": "<path d='M4.2 17.5a9 9 0 1 1 15.6 0'/><path d='M12 14.5l3.6-4.2'/><circle cx='12' cy='14.5' r='1.3'/>",
    "v_table": "<rect x='3' y='4' width='18' height='16' rx='2'/><path d='M3 9h18M3 13.7h18M7 16.8h6M7 11.3h8'/>",
    "v_matrix": "<path d='M3 9h18V6a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2z' fill='currentColor' fill-opacity='.25' stroke='none'/><path d='M3 9h6v11H5a2 2 0 0 1-2-2z' fill='currentColor' fill-opacity='.25' stroke='none'/><rect x='3' y='4' width='18' height='16' rx='2'/><path d='M3 9h18M3 14.5h18M9 4v16M15 4v16'/>",
    "v_slicer": "<rect x='3.5' y='4.5' width='4' height='4' rx='1'/><rect x='3.5' y='10' width='4' height='4' rx='1'/><rect x='3.5' y='15.5' width='4' height='4' rx='1'/><path d='M4.5 6.6l1 .9 1.4-1.8'/><path d='M11 6.5h9M11 12h9M11 17.5h9'/>",
    "v_treemap": "<rect x='3' y='4' width='18' height='16' rx='2'/><path d='M12 4v16M12 11h9M16.5 11v9M3 14h9'/>",
    "v_tree": "<circle cx='5' cy='12' r='2'/><circle cx='19' cy='5.5' r='2'/><circle cx='19' cy='12' r='2'/><circle cx='19' cy='18.5' r='2'/><path d='M7 12h10M7 12c5 0 5-6.5 10-6.5M7 12c5 0 5 6.5 10 6.5'/>",
    "v_ai": "<path d='M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z'/><path d='M18.5 15.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8z'/>",
    "v_custom": "<path d='M4 7h3a1 1 0 0 0 1-1V5a2 2 0 1 1 4 0v1a1 1 0 0 0 1 1h3a1 1 0 0 1 1 1v3a1 1 0 0 0 1 1h1a2 2 0 1 1 0 4h-1a1 1 0 0 0-1 1v3a1 1 0 0 1-1 1h-3a1 1 0 0 1-1-1v-1a2 2 0 1 0-4 0v1a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-3a1 1 0 0 1 1-1h1a2 2 0 1 0 0-4H4a1 1 0 0 1-1-1V8a1 1 0 0 1 1-1z'/>",
    "v_generic": "<rect x='3' y='3' width='18' height='18' rx='2'/><path d='M7.5 16.5v-3M12 16.5V8M16.5 16.5v-5.5'/>",
    "missing": "<path d='M12 9.5v3.5M12 17h.01'/><path d='M10.3 3.9 1.9 18a2 2 0 0 0 1.7 3h16.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z'/>",
    "hidden": "<path d='M3 3l18 18'/><path d='M10.6 10.6a2 2 0 0 0 2.8 2.8'/><path d='M9.4 5.4A9.6 9.6 0 0 1 12 5c4 0 7.3 2.3 10 7-.8 1.4-1.7 2.6-2.6 3.6M6.6 6.6C4.8 7.8 3.3 9.6 2 12c2.7 4.7 6 7 10 7 1.6 0 3.1-.4 4.4-1.1'/>",
    "key": "<circle cx='8' cy='15' r='4'/><path d='M10.8 12.2 20 3M17 6l3 3M14.5 8.5l2 2'/>",
    "filter": "<path d='M4 4h16v2.2a2 2 0 0 1-.6 1.4L14 13v7l-4-2v-5L4.6 7.6A2 2 0 0 1 4 6.2z'/>",
    "o_text": "<path d='M5 7V4.5h14V7M12 4.5v15M9 19.5h6'/>",
    "o_image": "<rect x='3' y='5' width='18' height='14' rx='2'/><circle cx='8.5' cy='10' r='1.6'/><path d='M21 15.5l-4.5-4.5L7 19'/>",
    "o_button": "<rect x='2.5' y='5' width='19' height='10' rx='3'/><path d='M13 12l1.4 8.5 1.9-3.3 3.3 3.3 1.4-1.4-3.3-3.3 3.3-1.9z' fill='currentColor' stroke='none'/>",
    "o_shape": "<rect x='3' y='3' width='10' height='10' rx='1'/><circle cx='15.5' cy='15.5' r='5.5'/>",
    "ui_hide": "<path d='M6 7l5 5-5 5M13 7l5 5-5 5'/>",
    "ui_show": "<path d='M18 7l-5 5 5 5M11 7l-5 5 5 5'/>",
    "nav_lineage": "<rect x='2' y='9' width='5' height='6' rx='1'/><rect x='17' y='3' width='5' height='6' rx='1'/><rect x='17' y='15' width='5' height='6' rx='1'/><path d='M7 12h2.5c2.5 0 2.5-6 5-6H17M9.5 12c2.5 0 2.5 6 5 6H17'/>",
    "nav_workspace": "<rect x='3' y='3' width='7' height='7' rx='1.4'/><rect x='14' y='3' width='7' height='7' rx='1.4'/><rect x='3' y='14' width='7' height='7' rx='1.4'/><rect x='14' y='14' width='7' height='7' rx='1.4'/>",
    "ui_scope": "<path d='M4 6h10M18 6h2M4 12h4M12 12h8M4 18h10M18 18h2'/><circle cx='16' cy='6' r='2'/><circle cx='10' cy='12' r='2'/><circle cx='16' cy='18' r='2'/>",
    "nav_report": "<rect x='3' y='4' width='18' height='16' rx='2'/><path d='M3 8.5h18'/><rect x='6' y='11.5' width='5' height='5.5' rx='.6'/><path d='M14 12.5h4M14 15.5h4'/>",
    "nav_model": "<rect x='2.5' y='3.5' width='9' height='8' rx='1.2'/><path d='M2.5 6.5h9'/><rect x='12.5' y='12.5' width='9' height='8' rx='1.2'/><path d='M12.5 15.5h9'/><path d='M7 11.5v5h5.5'/><circle cx='7' cy='16.5' r='.9' fill='currentColor'/>",
    "nav_health": "<path d='M3 12h4l2.2-5.5 4.2 11 2.3-5.5H21'/>",
    "ws_model": "<rect x='2.5' y='3.5' width='9' height='8' rx='1.2'/><path d='M2.5 6.5h9'/><rect x='12.5' y='12.5' width='9' height='8' rx='1.2'/><path d='M12.5 15.5h9'/><path d='M7 11.5v5h5.5'/><circle cx='7' cy='16.5' r='.9' fill='currentColor'/>",
    "ui_search": "<circle cx='10.5' cy='10.5' r='6.5'/><path d='M20 20l-4.8-4.8'/>",
    "ui_eye": "<path d='M2 12c2.7-4.7 6-7 10-7s7.3 2.3 10 7c-2.7 4.7-6 7-10 7s-7.3-2.3-10-7z'/><circle cx='12' cy='12' r='3'/>",
    "ui_chev": "<path d='M6 9l6 6 6-6'/>",
    "ui_download": "<path d='M12 4v11M7 10l5 5 5-5M5 20h14'/>",
    "ui_copy": "<rect x='9' y='9' width='12' height='12' rx='2'/><path d='M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1'/>",
    "ui_sun": "<circle cx='12' cy='12' r='4'/><path d='M12 2.5v2M12 19.5v2M4.6 4.6l1.4 1.4M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4'/>",
    "ui_moon": "<path d='M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z'/>",
    "ui_appearance": "<circle cx='12' cy='12' r='9'/><path d='M12 3v18'/><path d='M12 3a9 9 0 0 1 0 18z' fill='currentColor' stroke='none'/>",
    "ui_info": "<circle cx='12' cy='12' r='9'/><path d='M12 11v5M12 8h.01'/>",
    "ui_close": "<path d='M6 6l12 12M18 6L6 18'/>",
    "ui_gear": "<circle cx='12' cy='12' r='3'/><path d='M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z'/>",
    # Settings (30 Dec, the design system's Settings boards): back, the overview's grid and the row-actions pointer.
    "ui_back": "<path d='M19 12H5M11 6l-6 6 6 6'/>",
    "ui_grid": "<rect x='3' y='3' width='7' height='7' rx='1.4'/><rect x='14' y='3' width='7' height='7' rx='1.4'/><rect x='3' y='14' width='7' height='7' rx='1.4'/><rect x='14' y='14' width='7' height='7' rx='1.4'/>",
    "ui_pointer": "<path d='M8 13V5.5a1.5 1.5 0 0 1 3 0V12'/><path d='M11 11.5v-2a1.5 1.5 0 0 1 3 0v2.5'/><path d='M14 12v-1a1.5 1.5 0 0 1 3 0v4.5a5.5 5.5 0 0 1-5.5 5.5H11a5 5 0 0 1-4.2-2.3L4.4 16a1.5 1.5 0 0 1 2.5-1.7L8 16'/>",
    "ui_check": "<path d='M5 12.5l4.5 4.5L19 7.5'/>",
    # View headers (approved 1 Jan 2027): the Filters button's lines and the map toolbar's zoom and fit.
    "ui_filters": "<path d='M3 6h18M7 12h10M10 18h4'/>",
    "ui_plus": "<path d='M12 5v14M5 12h14'/>",
    "ui_minus": "<path d='M5 12h14'/>",
    "ui_arrow": "<path d='M7 17L17 7'/><path d='M8 7h9v9'/>",
    "ui_lock": "<rect x='5' y='11' width='14' height='9' rx='2'/><path d='M8 11V8a4 4 0 0 1 8 0v3'/>",
    "ui_reset": "<path d='M3 12a9 9 0 1 0 3-6.7L3 8'/><path d='M3 3v5h5'/>",
    "ui_local": "<circle cx='12' cy='12' r='3'/><path d='M12 3v3M12 18v3M3 12h3M18 12h3'/>",
    "ui_dock": "<rect x='3' y='4' width='18' height='16' rx='2'/><path d='M15 4v16'/><path d='M18 10v4'/>",
    "dock_top": "<rect x='3' y='4' width='18' height='16' rx='2'/><rect x='15.5' y='6' width='2.5' height='5' rx='1' fill='currentColor' stroke='none'/>",
    "dock_right": "<rect x='3' y='4' width='18' height='16' rx='2'/><rect x='15.5' y='9.5' width='2.5' height='5' rx='1' fill='currentColor' stroke='none'/>",
    "dock_bottom": "<rect x='3' y='4' width='18' height='16' rx='2'/><rect x='15.5' y='13' width='2.5' height='5' rx='1' fill='currentColor' stroke='none'/>",
    "ui_fit": "<path d='M4 9V5a1 1 0 0 1 1-1h4M15 4h4a1 1 0 0 1 1 1v4M20 15v4a1 1 0 0 1-1 1h-4M9 20H5a1 1 0 0 1-1-1v-4'/>",
    "fieldparam": "<rect x='3' y='4' width='18' height='16' rx='2'/><path d='M3 9.5h18'/><path d='M6 13.5h3.5M13 13.5h5'/><circle cx='11.2' cy='13.5' r='1.7'/><path d='M6 17.5h6.5M16 17.5h2'/><circle cx='14.2' cy='17.5' r='1.7'/>",
    "ws_in": "<path d='M3 12h11M10 8l4 4-4 4'/><path d='M19 6v12'/>",
    "ws_out": "<path d='M5 6v12'/><path d='M9 12h11M16 8l4 4-4 4'/>",
    "ui_up": "<path d='M3 12h11M10 8l4 4-4 4'/><path d='M19 6v12'/>",
    "ui_down": "<path d='M5 6v12'/><path d='M9 12h11M16 8l4 4-4 4'/>",
    "relationship": "<path d='M3 12h18'/><path d='M7 7.5v9'/><path d='M15 12l6-5M15 12l6 5'/>",
    "nav_summary": "<rect x='3' y='3' width='18' height='18' rx='2'/><path d='M8 17v-5M12 17V7M16 17v-3'/>",
    "ui_fix": "<path d='M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.8-3.8a6 6 0 0 1-7.9 7.9l-6.9 6.9a2.1 2.1 0 0 1-3-3l6.9-6.9a6 6 0 0 1 7.9-7.9z'/>",
    "nav_ai": "<path d='M10.5 3.5l1.7 4.6 4.6 1.7-4.6 1.7-1.7 4.6-1.7-4.6-4.6-1.7 4.6-1.7z'/><path d='M18 14l.9 2.3 2.3.9-2.3.9-.9 2.3-.9-2.3-2.3-.9 2.3-.9z'/>",
    "arrow_one": "<path d='M3.5 12h15'/><path d='M13.5 7l5 5-5 5'/>",
    "arrow_both": "<path d='M3 12h18'/><path d='M7.5 7l-4.5 5 4.5 5'/><path d='M16.5 7l4.5 5-4.5 5'/>",
}

# The options of segmented controls (Map, Graph, Compact, Detailed and so on) and Sort by's directions: from the design system's
# src/icons.json, on the same 24x24 grid.
ICONS.update(
    {
        "seg_map": "<rect x='3' y='4' width='6.5' height='5' rx='1.2'/><rect x='3' y='15' width='6.5' height='5' rx='1.2'/><rect x='14.5' y='9.5' width='6.5' height='5' rx='1.2'/><path d='M9.5 6.5h1.5a1.5 1.5 0 0 1 1.5 1.5v8a1.5 1.5 0 0 1-1.5 1.5H9.5M12.5 12h2'/>",
        "seg_graph": "<circle cx='6' cy='6.5' r='2.5'/><circle cx='18' cy='9' r='2.5'/><circle cx='9.5' cy='18' r='2.5'/><path d='M8.4 7l7.2 1.5M6.8 8.9l1.9 6.7M16.4 11l-5.2 5.1'/>",
        "seg_compact": "<rect x='4' y='4.5' width='16' height='4' rx='1.2'/><rect x='4' y='10' width='16' height='4' rx='1.2'/><rect x='4' y='15.5' width='16' height='4' rx='1.2'/>",
        "seg_detailed": "<rect x='4' y='3' width='16' height='8' rx='1.6'/><rect x='4' y='13' width='16' height='8' rx='1.6'/><path d='M7.5 6h6M7.5 8.2h3.5M7.5 16h6M7.5 18.2h3.5'/>",
        "seg_list": "<path d='M9.5 6h10.5M9.5 12h10.5M9.5 18h10.5'/><path d='M4.5 6h.01M4.5 12h.01M4.5 18h.01' stroke-width='3'/>",
        "seg_diagram": "<rect x='3' y='3.5' width='8' height='7' rx='1.4'/><rect x='13' y='13.5' width='8' height='7' rx='1.4'/><path d='M7 10.5v4.5a2 2 0 0 0 2 2h4'/>",
        "seg_byrule": "<path d='M10.5 6h9.5M10.5 12h9.5M10.5 18h9.5'/><path d='M3.5 6l1.5 1.5L7.5 5M3.5 12l1.5 1.5 2.5-2.5M3.5 18l1.5 1.5 2.5-2.5'/>",
        "seg_byitem": "<path d='M12 3 4 7.5v9L12 21l8-4.5v-9z'/><path d='M4 7.5 12 12l8-4.5M12 12v9'/>",
        "seg_leaveout": "<rect x='4' y='4' width='16' height='16' rx='3'/><path d='M9 9l6 6M15 9l-6 6'/>",
        "seg_keeponly": "<rect x='4' y='4' width='16' height='16' rx='3'/><path d='M8 12.5l3 3 5-6'/>",
        "sort_desc": "<path d='M4 6h9M4 12h6M4 18h3'/><path d='M18 5v14M15 16l3 3 3-3'/>",
        "sort_asc": "<path d='M4 6h3M4 12h6M4 18h9'/><path d='M18 19V5M15 8l3-3 3 3'/>",
        "sev_error": "<circle cx='12' cy='12' r='9'/><path d='M15 9l-6 6M9 9l6 6'/>",
        "sev_warning": "<path d='M10.3 3.9 2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z'/><path d='M12 9v4M12 17h.01'/>",
        "sev_info": "<circle cx='12' cy='12' r='9'/><path d='M12 11v5M12 8h.01'/>",
        "sev_pass": "<circle cx='12' cy='12' r='9'/><path d='M8 12.5l2.5 2.5L16 9.5'/>",
        "ui_cleanup": "<path d='M12 3v6'/><path d='M7 12a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v2H7z'/><path d='M7 14l-2 7h14l-2-7'/><path d='M9.5 21l1-4M14.5 21l-1-4'/>",
        "ui_filefilter": "<path d='M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z'/><path d='M14 3v5h5'/><path d='M9 14h6'/>",
    }
)

SOURCE_ICONS = [
    (("file.contents",), "file"),
    (("folder.", "hdfs."), "folder"),
    (("web.", "odata."), "web"),
    (
        (
            "sharepoint.",
            "azurestorage.",
            "azuredatalakestorage.",
            "lakehouse.",
            "fabric.",
            "powerplatform.",
            "powerbi.",
            "commondataservice.",
            "dataverse.",
            "salesforce.",
            "exchange.",
            "dynamics365",
            "googleanalytics.",
            "activedirectory.",
            "anaplan.",
            "cdm.",
        ),
        "cloud",
    ),
    (("python.", "r.execute"), "script"),
]

VISUAL_ICONS = {
    "clusteredColumnChart": "v_column",
    "columnChart": "v_column",
    "hundredPercentStackedColumnChart": "v_column",
    "clusteredBarChart": "v_bar",
    "barChart": "v_bar",
    "hundredPercentStackedBarChart": "v_bar",
    "lineChart": "v_line",
    "areaChart": "v_area",
    "stackedAreaChart": "v_area",
    "hundredPercentStackedAreaChart": "v_area",
    "lineClusteredColumnComboChart": "v_combo",
    "lineStackedColumnComboChart": "v_combo",
    "ribbonChart": "v_ribbon",
    "waterfallChart": "v_waterfall",
    "funnel": "v_funnel",
    "pieChart": "v_pie",
    "donutChart": "v_donut",
    "scatterChart": "v_scatter",
    "map": "v_map",
    "filledMap": "v_map",
    "shapeMap": "v_map",
    "azureMap": "v_map",
    "card": "v_card",
    "cardVisual": "v_card",
    "multiRowCard": "v_multicard",
    "kpi": "v_kpi",
    "gauge": "v_gauge",
    "tableEx": "v_table",
    "pivotTable": "v_matrix",
    "slicer": "v_slicer",
    "listSlicer": "v_slicer",
    "textSlicer": "v_slicer",
    "advancedSlicerVisual": "v_slicer",
    "treemap": "v_treemap",
    "decompositionTreeVisual": "v_tree",
    "keyDriversVisual": "v_ai",
    "qnaVisual": "v_ai",
    "aiNarratives": "v_ai",
    "scorecard": "v_ai",
    "textbox": "o_text",
    "image": "o_image",
    "shape": "o_shape",
    "basicShape": "o_shape",
    "actionButton": "o_button",
    "pageNavigator": "o_button",
    "bookmarkNavigator": "o_button",
}


def source_icon(fn):
    low = (fn or "").lower()
    for prefixes, name in SOURCE_ICONS:
        if low.startswith(prefixes):
            return name
    return "db"


def visual_icon(vtype):
    if vtype in VISUAL_ICONS:
        return VISUAL_ICONS[vtype]
    if pretty_visual(vtype) == "Custom visual":
        return "v_custom"
    return "v_generic"


def svg_tree(markup: str) -> list:
    """SVG markup as a list of [tag, {attribute: value}, children] nodes.

    The page builds its icons and logo from these trees with createElementNS, so it
    never has to parse markup at run time.
    """
    root = ET.fromstring("<svg>" + markup + "</svg>")

    def node(el):
        kids = [node(k) for k in el]
        out = [el.tag, dict(el.attrib)]
        if kids:
            out.append(kids)
        return out

    return [node(k) for k in root]


def icon_trees() -> dict:
    """Every icon, plus the TrailsBI logo under "_logo", as element trees for the page."""
    trees = {name: svg_tree(markup) for name, markup in ICONS.items()}
    trees["_logo"] = svg_tree(LOGO_SVG)
    return trees
