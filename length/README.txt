Length QGIS plugin (version 3.0)
--------------------------------
What it does:
1. Checks 'PHOTO_ID' on active layer.
2. Runs Points to Path -> Explode Lines (keeping attributes 'begin' and 'end').
3. Adds LENGTH = $length field.
4. Deletes features where LENGTH > 25.
5. Merges remaining features into one feature, preserving 'begin' and 'end' values from the first remaining feature.
Installation: unzip into QGIS plugins folder, restart QGIS, enable plugin.
