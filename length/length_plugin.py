# -*- coding: utf-8 -*-
"""
QGIS plugin 'Length' - version 3 FAST OPTIMIZED
- Same logic as v3
- Faster merging using unaryUnion()
- Faster deletion
- Preserves begin/end
"""

from qgis.PyQt.QtWidgets import QAction, QMessageBox
from qgis.core import (
    QgsProject, QgsVectorLayer, QgsExpression,
    QgsFeature, QgsGeometry
)
import processing
import os


class LengthPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        self.action = None

    def initGui(self):
        self.action = QAction("Length v3", self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addPluginToMenu("&Length", self.action)
        self.iface.addToolBarIcon(self.action)

    def unload(self):
        if self.action:
            self.iface.removePluginMenu("&Length", self.action)
            self.iface.removeToolBarIcon(self.action)

    def _show_error(self, text):
        QMessageBox.critical(self.iface.mainWindow(), "Length plugin - Error", text)

    def _show_info(self, text):
        QMessageBox.information(self.iface.mainWindow(), "Length plugin", text)

    def run(self):
        layer = self.iface.activeLayer()
        if not layer:
            self._show_error("No active layer selected.")
            return

        if "PHOTO_ID" not in [f.name() for f in layer.fields()]:
            self._show_error("PHOTO_ID column not found")
            return

        project = QgsProject.instance()

        try:
            # 1️⃣ Points to Path
            res1 = processing.run(
                "native:pointstopath",
                {
                    'INPUT': layer,
                    'ORDER_EXPRESSION': '"PHOTO_ID"',
                    'GROUP_EXPRESSION': None,
                    'CLOSE_PATH': False,
                    'OUTPUT': 'memory:'
                }
            )

            # 2️⃣ Explode Lines
            res2 = processing.run(
                "native:explodelines",
                {
                    'INPUT': res1['OUTPUT'],
                    'OUTPUT': 'memory:'
                }
            )

            # 3️⃣ Add LENGTH field using field calculator (same as original logic)
            res3 = processing.run(
                "native:fieldcalculator",
                {
                    'INPUT': res2['OUTPUT'],
                    'FIELD_NAME': 'LENGTH',
                    'FIELD_TYPE': 1,
                    'FIELD_LENGTH': 24,
                    'FIELD_PRECISION': 6,
                    'NEW_FIELD': True,
                    'FORMULA': '$length',
                    'OUTPUT': 'memory:'
                }
            )

            final_layer = res3['OUTPUT']
            if isinstance(final_layer, str):
                final_layer = QgsVectorLayer(final_layer, "Exploded_with_LENGTH", "memory")

            if not final_layer or not final_layer.isValid():
                self._show_error("Failed to create final layer.")
                return

            project.addMapLayer(final_layer)

            provider = final_layer.dataProvider()

            # 4️⃣ Fast deletion (no manual editing loop)
            ids_to_delete = [
                f.id()
                for f in final_layer.getFeatures()
                if f['LENGTH'] is not None and float(f['LENGTH']) > 25.0
            ]

            if ids_to_delete:
                provider.deleteFeatures(ids_to_delete)

            final_layer.updateExtents()

            remaining = list(final_layer.getFeatures())

            if not remaining:
                self._show_info("No remaining features after deleting LENGTH > 25.")
                return

            # 5️⃣ FAST MERGE USING unaryUnion (C++ level)
            if len(remaining) > 1:
                geometries = [f.geometry() for f in remaining]

                merged_geom = QgsGeometry.unaryUnion(geometries)

                # Preserve attributes from first feature
                attr_values = remaining[0].attributes()

                # Delete all existing features in one call
                provider.deleteFeatures([f.id() for f in remaining])

                merged_feat = QgsFeature(final_layer.fields())
                merged_feat.setGeometry(merged_geom)
                merged_feat.setAttributes(attr_values)

                provider.addFeatures([merged_feat])
                final_layer.updateExtents()

            # 6️⃣ Recalculate LENGTH once after merge (same behaviour)
            final_layer.startEditing()
            expression = QgsExpression('$length')
            context = final_layer.createExpressionContext()

            for f in final_layer.getFeatures():
                context.setFeature(f)
                f['LENGTH'] = expression.evaluate(context)
                final_layer.updateFeature(f)

            final_layer.commitChanges()

            self._show_info(
                "Completed (FAST MODE): LENGTH computed, >25 deleted, merged using unaryUnion()."
            )

        except Exception as e:
            self._show_error("Error: {}".format(str(e)))