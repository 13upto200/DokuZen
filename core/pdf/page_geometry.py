#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DokuZen Pro - Seitenkoordinaten
===============================
PyMuPDF legt Inhalte in den Koordinaten der ungedrehten Seite ab. Dialoge und
Vorschau rechnen dagegen mit der Seite, wie sie angezeigt wird (Punkte, Ursprung
oben links). Diese Funktionen übersetzen zwischen beiden.
"""

from contextlib import contextmanager


def displayed_to_page(page, shape):
    """Rechteck oder Punkt der angezeigten Seite in Koordinaten der ungedrehten Seite."""
    return shape * page.derotation_matrix if page.rotation else shape


def page_to_displayed(page, shape):
    """Umkehrung von :func:`displayed_to_page`."""
    return shape * page.rotation_matrix if page.rotation else shape


@contextmanager
def unrotated(page):
    """Hebt die Seitendrehung vorübergehend auf und liefert sie in Grad."""
    rotation = page.rotation
    if rotation:
        page.set_rotation(0)
    try:
        yield rotation
    finally:
        if rotation:
            page.set_rotation(rotation)
