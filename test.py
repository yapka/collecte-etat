# -*- coding: utf-8 -*-
"""
Collecte État Plugin
Plugin pour la collecte terrain avec QField
"""

from qgis.PyQt.QtCore import QSettings, QTranslator, QCoreApplication, Qt, QVariant
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QMessageBox, QFileDialog
from qgis.core import (
    QgsVectorLayer, QgsField, QgsProject, QgsVectorFileWriter,
    QgsEditorWidgetSetup, QgsDefaultValue, QgsFieldConstraints,
    QgsMarkerSymbol, QgsRendererCategory, QgsCategorizedSymbolRenderer
)

from .resources import *
from .collecte_etat_plugin_dialog import CollecteEtatPluginDialog
import os.path


class CollecteEtatPlugin:
    """Plugin QGIS Collecte État"""

    def __init__(self, iface):
        """Constructeur"""
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)

        # Initialiser les variables
        self.actions = []
        self.menu = self.tr(u'&Collecte État')
        self.first_start = None

    def tr(self, message):
        """Traduction"""
        return QCoreApplication.translate('CollecteEtatPlugin', message)

    def add_action(
            self,
            icon_path,
            text,
            callback,
            enabled_flag=True,
            add_to_menu=True,
            add_to_toolbar=True,
            status_tip=None,
            whats_this=None,
            parent=None):
        """Ajouter une action au menu et à la barre d'outils"""

        icon = QIcon(icon_path)
        action = QAction(icon, text, parent)
        action.triggered.connect(callback)
        action.setEnabled(enabled_flag)

        if status_tip is not None:
            action.setStatusTip(status_tip)

        if whats_this is not None:
            action.setWhatsThis(whats_this)

        if add_to_toolbar:
            self.iface.addToolBarIcon(action)

        if add_to_menu:
            self.iface.addPluginToVectorMenu(
                self.menu,
                action)

        self.actions.append(action)

        return action

    def initGui(self):
        """Créer l'interface utilisateur"""

        icon_path = os.path.join(self.plugin_dir, 'icon.png')

        # Action 1: Configuration complète
        self.add_action(
            icon_path,
            text=self.tr(u'⚡ Configuration complète automatique'),
            callback=self.run_complete,
            parent=self.iface.mainWindow())

        # Action 2: Créer couche uniquement
        self.add_action(
            icon_path,
            text=self.tr(u'Créer une couche Collecte État'),
            callback=self.run_create,
            parent=self.iface.mainWindow(),
            add_to_toolbar=False)

        # Action 3: Configurer formulaire
        self.add_action(
            icon_path,
            text=self.tr(u'Configurer le formulaire'),
            callback=self.run_config,
            parent=self.iface.mainWindow(),
            add_to_toolbar=False)

        # Action 4: Appliquer symbologie
        self.add_action(
            icon_path,
            text=self.tr(u'Appliquer la symbologie (Rouge/Vert)'),
            callback=self.run_symbology,
            parent=self.iface.mainWindow(),
            add_to_toolbar=False)

        self.first_start = True

    def unload(self):
        """Supprimer le plugin"""
        for action in self.actions:
            self.iface.removePluginVectorMenu(
                self.tr(u'&Collecte État'),
                action)
            self.iface.removeToolBarIcon(action)

    # =================================================================
    # MÉTHODES PRINCIPALES
    # =================================================================

    def run_complete(self):
        """Configuration complète automatique"""

        # Demander le chemin
        file_path, _ = QFileDialog.getSaveFileName(
            self.iface.mainWindow(),
            "Enregistrer le GeoPackage",
            "",
            "GeoPackage (*.gpkg)"
        )

        if not file_path:
            return

        try:
            # 1. Créer la couche
            layer = self.create_layer_gpkg(file_path)

            if not layer:
                raise Exception("Échec création de la couche")

            # 2. Configurer le formulaire
            self.configure_form_layer(layer)

            # 3. Appliquer la symbologie
            self.apply_symbology_layer(layer)

            # Message de succès
            QMessageBox.information(
                self.iface.mainWindow(),
                "✅ Configuration terminée",
                f"✅ CONFIGURATION COMPLÈTE TERMINÉE!\n\n"
                f"📂 Fichier: {file_path}\n"
                f"📍 Type: POINT\n"
                f"📊 10 champs configurés\n"
                f"🎨 Symbologie rouge/vert appliquée\n\n"
                f"⚠️ ÉTAPES MANUELLES RESTANTES:\n\n"
                f"1️⃣ Configurer les expressions de visibilité:\n"
                f"   • Type_entite\n"
                f"   • Photo\n"
                f'   Expression: "Etat_du_lieu" = \'Présence entité\'\n\n'
                f"2️⃣ Créer le dossier DCIM pour les photos\n\n"
                f"3️⃣ Sauvegarder le projet QGIS\n\n"
                f"4️⃣ Configurer QField Sync"
            )

        except Exception as e:
            QMessageBox.critical(
                self.iface.mainWindow(),
                "❌ Erreur",
                f"Erreur: {str(e)}"
            )

    def run_create(self):
        """Créer uniquement la couche"""

        file_path, _ = QFileDialog.getSaveFileName(
            self.iface.mainWindow(),
            "Enregistrer le GeoPackage",
            "",
            "GeoPackage (*.gpkg)"
        )

        if not file_path:
            return

        try:
            layer = self.create_layer_gpkg(file_path)

            if layer:
                QMessageBox.information(
                    self.iface.mainWindow(),
                    "✅ Succès",
                    f"✅ Couche créée avec succès!\n\n"
                    f"📂 {file_path}\n"
                    f"📍 Type: POINT\n"
                    f"📊 10 champs"
                )
        except Exception as e:
            QMessageBox.critical(
                self.iface.mainWindow(),
                "❌ Erreur",
                f"Erreur: {str(e)}"
            )

    def run_config(self):
        """Configurer le formulaire de la couche active"""

        layer = self.iface.activeLayer()

        if not layer:
            QMessageBox.warning(
                self.iface.mainWindow(),
                "⚠️ Attention",
                "Aucune couche sélectionnée!\n\nVeuillez sélectionner la couche 'Collecte_Etat'"
            )
            return

        if layer.name() != "Collecte_Etat":
            reply = QMessageBox.question(
                self.iface.mainWindow(),
                "⚠️ Confirmation",
                f"La couche active est '{layer.name()}' et non 'Collecte_Etat'.\n\n"
                f"Voulez-vous quand même configurer cette couche?",
                QMessageBox.Yes | QMessageBox.No
            )

            if reply == QMessageBox.No:
                return

        try:
            self.configure_form_layer(layer)

            QMessageBox.information(
                self.iface.mainWindow(),
                "✅ Succès",
                "✅ Formulaire configuré!\n\n"
                "⚠️ N'oubliez pas de configurer MANUELLEMENT:\n\n"
                "1. Expression de visibilité pour Type_entite\n"
                "2. Expression de visibilité pour Photo\n\n"
                'Expression: "Etat_du_lieu" = \'Présence entité\''
            )

        except Exception as e:
            QMessageBox.critical(
                self.iface.mainWindow(),
                "❌ Erreur",
                f"Erreur: {str(e)}"
            )

    def run_symbology(self):
        """Appliquer la symbologie à la couche active"""

        layer = self.iface.activeLayer()

        if not layer:
            QMessageBox.warning(
                self.iface.mainWindow(),
                "⚠️ Attention",
                "Aucune couche sélectionnée!"
            )
            return

        try:
            self.apply_symbology_layer(layer)

            QMessageBox.information(
                self.iface.mainWindow(),
                "✅ Succès",
                "✅ Symbologie appliquée!\n\n"
                "🔴 Rouge = Absence d'entité\n"
                "🟢 Vert = Présence entité\n"
                "⚪ Gris = Non renseigné"
            )

        except Exception as e:
            QMessageBox.critical(
                self.iface.mainWindow(),
                "❌ Erreur",
                f"Erreur: {str(e)}"
            )

    # =================================================================
    # MÉTHODES UTILITAIRES
    # =================================================================

    def create_layer_gpkg(self, file_path):
        """Créer la couche GeoPackage"""

        # Créer couche en mémoire
        layer = QgsVectorLayer("Point?crs=EPSG:4326", "Collecte_Etat", "memory")
        provider = layer.dataProvider()

        # Ajouter les champs
        provider.addAttributes([
            QgsField("Fid", QVariant.Int),
            QgsField("Date_collecte", QVariant.Date),
            QgsField("Nom_equipe", QVariant.String, len=100),
            QgsField("Nom_agent", QVariant.String, len=100),
            QgsField("Zone_Interv", QVariant.String, len=100),
            QgsField("Nom_Voie", QVariant.String, len=200),
            QgsField("Etat_du_lieu", QVariant.String, len=50),
            QgsField("Type_entite", QVariant.String, len=100),
            QgsField("Photo", QVariant.String, len=255),
            QgsField("Commentaire", QVariant.String, len=500)
        ])

        layer.updateFields()

        # Sauvegarder en GeoPackage
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName = "GPKG"
        options.layerName = "Collecte_Etat"

        error = QgsVectorFileWriter.writeAsVectorFormatV3(
            layer,
            file_path,
            QgsProject.instance().transformContext(),
            options
        )

        if error[0] != QgsVectorFileWriter.NoError:
            raise Exception(f"Erreur création: {error}")

        # Charger la couche
        layer_gpkg = QgsVectorLayer(
            f"{file_path}|layername=Collecte_Etat",
            "Collecte_Etat",
            "ogr"
        )

        if not layer_gpkg.isValid():
            raise Exception("Couche invalide après création")

        QgsProject.instance().addMapLayer(layer_gpkg)

        return layer_gpkg

    def configure_form_layer(self, layer):
        """Configurer le formulaire d'une couche"""

        fields = layer.fields()
        form_config = layer.editFormConfig()

        # 1. Fid - Auto-incrémentation
        idx = fields.indexOf('Fid')
        if idx >= 0:
            layer.setDefaultValueDefinition(idx, QgsDefaultValue('coalesce(maximum("Fid"), 0) + 1'))
            layer.setEditorWidgetSetup(idx, QgsEditorWidgetSetup('TextEdit', {'IsMultiline': False}))
            form_config.setReadOnly(idx, True)

        # 2. Date_collecte
        idx = fields.indexOf('Date_collecte')
        if idx >= 0:
            layer.setDefaultValueDefinition(idx, QgsDefaultValue('to_date(now())'))
            layer.setEditorWidgetSetup(idx, QgsEditorWidgetSetup('DateTime', {
                'display_format': 'dd/MM/yyyy',
                'field_format': 'yyyy-MM-dd',
                'calendar_popup': True,
                'allow_null': False
            }))

        # 3. Nom_equipe
        idx = fields.indexOf('Nom_equipe')
        if idx >= 0:
            layer.setEditorWidgetSetup(idx, QgsEditorWidgetSetup('ValueMap', {
                'map': [
                    {'Équipe 1': 'Équipe 1'},
                    {'Équipe 2': 'Équipe 2'},
                    {'Équipe 3': 'Équipe 3'},
                    {'Équipe Nord': 'Équipe Nord'},
                    {'Équipe Sud': 'Équipe Sud'},
                    {'Équipe Est': 'Équipe Est'},
                    {'Équipe Ouest': 'Équipe Ouest'}
                ]
            }))

        # 4. Nom_agent
        idx = fields.indexOf('Nom_agent')
        if idx >= 0:
            layer.setEditorWidgetSetup(idx, QgsEditorWidgetSetup('TextEdit', {
                'IsMultiline': False,
                'UseHtml': False
            }))

        # 5. Zone_Interv
        idx = fields.indexOf('Zone_Interv')
        if idx >= 0:
            layer.setEditorWidgetSetup(idx, QgsEditorWidgetSetup('ValueMap', {
                'map': [
                    {'Zone Nord - Abobo, Anyama, Adjamé': 'Zone_Nord'},
                    {'Zone Sud - Marcory, Koumassi, Port-Bouët': 'Zone_Sud'},
                    {'Zone Est - Bingerville, Abatta': 'Zone_Est'},
                    {'Zone Ouest - Yopougon, Attécoubé, Songon': 'Zone_Ouest'},
                    {'Zone Centre - Plateau, Cocody, Deux-Plateaux': 'Zone_Centre'}
                ]
            }))

        # 6. Nom_Voie
        idx = fields.indexOf('Nom_Voie')
        if idx >= 0:
            layer.setEditorWidgetSetup(idx, QgsEditorWidgetSetup('TextEdit', {
                'IsMultiline': False,
                'UseHtml': False
            }))

        # 7. Etat_du_lieu - CHAMP CLÉ
        idx = fields.indexOf('Etat_du_lieu')
        if idx >= 0:
            layer.setEditorWidgetSetup(idx, QgsEditorWidgetSetup('ValueMap', {
                'map': [
                    {'Absence d\'entité': 'Absence d\'entité'},
                    {'Présence entité': 'Présence entité'}
                ]
            }))
            layer.setFieldConstraint(idx, QgsFieldConstraints.ConstraintNotNull,
                                     QgsFieldConstraints.ConstraintStrengthHard)

        # 8. Type_entite
        idx = fields.indexOf('Type_entite')
        if idx >= 0:
            layer.setEditorWidgetSetup(idx, QgsEditorWidgetSetup('ValueMap', {
                'map': [
                    {'Panneau publicitaire': 'Panneau publicitaire'},
                    {'Panneau de signalisation': 'Panneau de signalisation'},
                    {'Panneau d\'affichage': 'Panneau d\'affichage'},
                    {'Panneau directionnel': 'Panneau directionnel'},
                    {'Poteau électrique': 'Poteau électrique'},
                    {'Abribus': 'Abribus'},
                    {'Kiosque': 'Kiosque'},
                    {'Autre': 'Autre'}
                ]
            }))

        # 9. Photo
        idx = fields.indexOf('Photo')
        if idx >= 0:
            layer.setEditorWidgetSetup(idx, QgsEditorWidgetSetup('ExternalResource', {
                'DocumentViewer': 1,
                'DocumentViewerHeight': 0,
                'DocumentViewerWidth': 0,
                'FileWidget': True,
                'FileWidgetButton': True,
                'FileWidgetFilter': 'Images (*.jpg *.jpeg *.png *.JPG *.JPEG *.PNG)',
                'RelativeStorage': 1,
                'StorageMode': 0,
                'DefaultRoot': './DCIM'
            }))

        # 10. Commentaire
        idx = fields.indexOf('Commentaire')
        if idx >= 0:
            layer.setEditorWidgetSetup(idx, QgsEditorWidgetSetup('TextEdit', {
                'IsMultiline': True,
                'UseHtml': False
            }))

        layer.setEditFormConfig(form_config)
        layer.updateFields()

    def apply_symbology_layer(self, layer):
        """Appliquer la symbologie à une couche"""

        # Symbole ROUGE
        symbol_rouge = QgsMarkerSymbol.createSimple({
            'name': 'circle',
            'color': '255,0,0,255',
            'size': '5',
            'outline_color': '0,0,0,255',
            'outline_width': '0.5'
        })

        # Symbole VERT
        symbol_vert = QgsMarkerSymbol.createSimple({
            'name': 'circle',
            'color': '0,255,0,255',
            'size': '5',
            'outline_color': '0,0,0,255',
            'outline_width': '0.5'
        })

        # Symbole GRIS
        symbol_gris = QgsMarkerSymbol.createSimple({
            'name': 'circle',
            'color': '150,150,150,255',
            'size': '4',
            'outline_color': '0,0,0,255',
            'outline_width': '0.5'
        })

        # Catégories
        categories = []

        categories.append(QgsRendererCategory(
            'Absence d\'entité',
            symbol_rouge,
            'Absence d\'entité'
        ))

        categories.append(QgsRendererCategory(
            'Présence entité',
            symbol_vert,
            'Présence entité'
        ))

        categories.append(QgsRendererCategory(
            '',
            symbol_gris,
            'Non renseigné'
        ))

        # Appliquer
        renderer = QgsCategorizedSymbolRenderer('Etat_du_lieu', categories)
        layer.setRenderer(renderer)
        layer.triggerRepaint()