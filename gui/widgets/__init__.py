#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DokuZen Pro - Widgets Module"""
from .global_search_bar import GlobalSearchBar, SearchResultsPopup
from .dropzone import SmartDropzoneWidget
from .pdf_page_view import PdfPageView

__all__ = [
    "GlobalSearchBar",
    "PdfPageView",
    "SearchResultsPopup",
    "SmartDropzoneWidget",
]

