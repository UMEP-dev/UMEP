# -*- coding: utf-8 -*-
"""
/***************************************************************************
 SuewsSimple
                                 A QGIS plugin
 SUEWS in simple mode
                              -------------------
        begin                : 2015-06-30
        git sha              : $Format:%H$
        copyright            : (C) 2015 by Fredrik Lindberg
        email                : fredrikl@gvc.gu.se
 ***************************************************************************/

/***************************************************************************
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 2 of the License, or     *
 *   (at your option) any later version.                                   *
 *                                                                         *
 ***************************************************************************/
"""

from __future__ import print_function
from __future__ import absolute_import
from pathlib import Path
import yaml
import sys
import webbrowser
import os.path
import shutil
import numpy as np
from ..Utilities.misc import get_resolution_from_umep_forcing
import f90nml
from ..suews_prepare_database.Utilities.db_functions import leaf_cycle_dict
from ..suewsmodel import suews_wrapper
from .suews_simple_dialog import SuewsSimpleDialog
from qgis.core import Qgis
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QFileDialog, QMessageBox
from qgis.PyQt.QtCore import QSettings, QTranslator, qVersion, QCoreApplication
from builtins import object
from builtins import range
from builtins import str
import logging
# try:
#     from future import standard_library
#     standard_library.install_aliases()
# except ImportError:
#     pass
# from .suewssimpleworker import Worker
# from ..suewsmodel import suewstask

try:
    nomatplot = 0
except ImportError:
    nomatplot = 1


class SuewsSimple(object):
    """QGIS Plugin Implementation."""

    def __init__(self, iface):
        # Save reference to the QGIS interface
        self.iface = iface
        # initialize plugin directory
        self.plugin_dir = os.path.dirname(__file__)
        # initialize locale
        #locale = QSettings().value("locale/userLocale")[0:2]
        locale = QSettings().value("locale/userLocale") or "en_US"  # fix issue 876
        locale = locale[:2]
        locale_path = os.path.join(
            self.plugin_dir, "i18n", "SuewsSimple_{}.qm".format(locale)
        )

        if os.path.exists(locale_path):
            self.translator = QTranslator()
            self.translator.load(locale_path)

            if qVersion() > "4.3.3":
                QCoreApplication.installTranslator(self.translator)

        # Create the dialog (after translation) and keep reference
        self.dlg = SuewsSimpleDialog()
        self.dlg.pushButtonIMPcalcBuild.clicked.connect(self.IMCP)
        self.dlg.pushButtonIMPcalcVeg.clicked.connect(self.IMCP)
        self.dlg.pushButtonLCFPcalc.clicked.connect(self.LCFP)
        self.dlg.pushButtonImport_IMPB.clicked.connect(self.import_file_IMPB)
        self.dlg.pushButtonImport_IMPV.clicked.connect(self.import_file_IMPV)
        self.dlg.pushButtonImport_LCFP.clicked.connect(self.import_file_LCFP)
        self.dlg.defaultButton.clicked.connect(self.set_default_settings)
        self.dlg.helpButton.clicked.connect(self.help)
        self.dlg.runButton.clicked.connect(self.start_progress)
        self.dlg.pushButtonSave.clicked.connect(self.folder_path)
        self.dlg.pushButtonImport.clicked.connect(self.met_file)
        # self.dlg.pushButtonImportInitial.clicked.connect(self.import_initial)
        # self.dlg.pushButtonExportInitial.clicked.connect(self.export_initial)

        self.fileDialog = QFileDialog()
        self.fileDialog.setNameFilter("(*Point_isotropic.txt)")

        self.fileDialogInit = QFileDialog()
        self.fileDialogInit.setNameFilter("(*.nml)")

        self.fileDialogMet = QFileDialog()
        self.fileDialogMet.setNameFilter("(*.txt)")

        self.fileDialogOut = QFileDialog()
        self.fileDialogOut.setFileMode(QFileDialog.FileMode.Directory)
        self.fileDialogOut.setOption(QFileDialog.Option.ShowDirsOnly, True)
        self.folderPathOut = None
        self.folderPath = None
        self.ret = 0

        # Declare instance attributes
        self.actions = []
        self.menu = self.tr("&Suews Simple")

        self.model_dir = os.path.normpath(
            self.plugin_dir + os.sep + os.pardir + os.sep + "suewsmodel"
        )
        # sys.path.append(self.model_dir)

        if not (os.path.isdir(self.model_dir + "/Input")):
            os.mkdir(self.model_dir + "/Input")

    # noinspection PyMethodMayBeStatic
    def tr(self, message):
        # noinspection PyTypeChecker,PyArgumentList,PyCallByClass
        return QCoreApplication.translate("SuewsSimple", message)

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
        parent=None,
    ):

        icon = QIcon(icon_path)
        action = QAction(icon, text, parent)
        action.triggered.connect(callback)
        action.setEnabled(enabled_flag)

        if status_tip is not None:
            action.setStatusTip(status_tip)

        if whats_this is not None:
            action.setWhatsThis(whats_this)

        if add_to_toolbar:
            self.toolbar.addAction(action)

        if add_to_menu:
            self.iface.addPluginToMenu(self.menu, action)

        self.actions.append(action)

        return action

    def initGui(self):
        """Create the menu entries and toolbar icons inside the QGIS GUI."""
        icon_path = ":/plugins/SuewsSimple/icon.png"
        self.add_action(
            icon_path,
            text=self.tr("SUEWS (simple)"),
            callback=self.run,
            parent=self.iface.mainWindow(),
        )

    def unload(self):
        """Removes the plugin menu item and icon from QGIS GUI."""
        for action in self.actions:
            self.iface.removePluginMenu(self.tr("&Suews Simple"), action)
            self.iface.removeToolBarIcon(action)
        # remove the toolbar
        del self.toolbar

    def run(self):

        try:
            pass
        except Exception as e:
            QMessageBox.critical(
                None,
                "SuPy library missing",
                "This plugin requires the supy package to be installed OR upgraded. "
                "See Section 2.3 in the UMEP-manual for further information on how "
                "to install missing/external python packages in QGIS3.",
            )
            return

        self.supylib = sys.modules["supy"].__path__[0]

        self.dlg.show()
        self.dlg.exec()

    def IMCP(self):
        QMessageBox.information(
            None,
            "Plugin moved",
            "This tool has moved to <b> UMEP for processing</b>, available via the QGIS Plugin Manager. Visit our online manual for more information."
            " After variables are generated, fetch file to change settings in this panel.",
        )

    def LCFP(self):
        QMessageBox.information(
            None,
            "Plugin moved",
            "This tool has moved to <b> UMEP for processing</b>, available via the QGIS Plugin Manager. Visit our online manual for more information."
            " After variables are generated, fetch file to change settings in this panel.",
        )

    def folder_path(self):
        self.fileDialogOut.open()
        result = self.fileDialogOut.exec()
        if result == 1:
            self.folderPathOut = self.fileDialogOut.selectedFiles()
            self.dlg.textOutput.setText(self.folderPathOut[0] + "/")

        self.dlg.runButton.setEnabled(True)

    def met_file(self):
        self.fileDialogMet.open()
        result = self.fileDialogMet.exec()
        if result == 1:
            self.folderPathMet = self.fileDialogMet.selectedFiles()
            self.dlg.textInputMetdata.setText(self.folderPathMet[0])

        self.dlg.runButton.setEnabled(True)

    def import_file_IMPB(self):
        self.fileDialog.open()
        result = self.fileDialog.exec()
        if result == 1:
            self.folderPath = self.fileDialog.selectedFiles()
            headernum = 1
            delim = " "
            try:
                data = np.loadtxt(
                    self.folderPath[0], skiprows=headernum, delimiter=delim
                )
            except:
                QMessageBox.critical(
                    self.dlg,
                    "Import Error",
                    "The file does not have the correct format",
                )
                return
            self.dlg.lineEdit_zHBuild.setText(str(data[2]))
            self.dlg.lineEdit_faiBuild.setText(str(data[1]))
            self.dlg.lineEdit_paiBuild.setText(str(data[0]))
            if self.dlg.pai_build.text():
                if np.abs(float(self.dlg.pai_build.text()) - data[0]) > 0.01:
                    self.iface.messageBar().pushMessage(
                        "Non-consistency warning",
                        "A relatively large difference in "
                        "building fraction between the DSM and the landcover grid was found: "
                        + str(float(self.dlg.pai_build.text()) - data[0]),
                        level=Qgis.MessageLevel.Warning,
                    )

    def import_file_IMPV(self):
        self.fileDialog.open()
        result = self.fileDialog.exec()
        if result == 1:
            self.folderPath = self.fileDialog.selectedFiles()
            headernum = 1
            delim = " "
            try:
                data = np.loadtxt(
                    self.folderPath[0], skiprows=headernum, delimiter=delim
                )
            except:
                QMessageBox.critical(
                    self.dlg,
                    "Import Error",
                    "The file does not have the correct format",
                )
                return
            self.dlg.lineEdit_zHveg.setText(str(data[2]))
            self.dlg.lineEdit_faiveg.setText(str(data[1]))
            self.dlg.lineEdit_paiveg.setText(str(data[0]))
            if self.dlg.pai_evergreen.text() or self.dlg.pai_decid.text():
                if (
                    np.abs(
                        float(self.dlg.pai_decid.text())
                        + float(self.dlg.pai_evergreen.text())
                        - data[0]
                    )
                    > 0.01
                ):
                    self.iface.messageBar().pushMessage(
                        "Non-consistency warning",
                        "A relatively large difference in "
                        "vegetation fraction between the canopy DSM and the landcover grid was found: "
                        + str(
                            float(self.dlg.pai_decid.text())
                            + float(self.dlg.pai_evergreen.text())
                            - data[0]
                        ),
                        level=Qgis.MessageLevel.Warning,
                    )

    def import_file_LCFP(self):
        self.fileDialog.open()
        result = self.fileDialog.exec()
        if result == 1:
            self.folderPath = self.fileDialog.selectedFiles()
            headernum = 1
            delim = " "
            try:
                data = np.loadtxt(
                    self.folderPath[0], skiprows=headernum, delimiter=delim
                )
            except:
                QMessageBox.critical(
                    self.dlg,
                    "Import Error",
                    "The file does not have the correct format",
                )
                return
            self.dlg.pai_paved.setText(str(data[0]))
            self.dlg.pai_build.setText(str(data[1]))
            self.dlg.pai_evergreen.setText(str(data[2]))
            self.dlg.pai_decid.setText(str(data[3]))
            self.dlg.pai_grass.setText(str(data[4]))
            self.dlg.pai_baresoil.setText(str(data[5]))
            self.dlg.pai_water.setText(str(data[6]))
            if self.dlg.lineEdit_paiBuild.text():
                if (
                    np.abs(float(self.dlg.lineEdit_paiBuild.text()) - data[1])
                    > 0.01
                ):
                    self.iface.messageBar().pushMessage(
                        "Non-consistency warning",
                        "A relatively large difference in "
                        "building fraction between the DSM and the landcover grid was found: "
                        + str(
                            float(self.dlg.lineEdit_paiBuild.text()) - data[1]
                        ),
                        level=Qgis.MessageLevel.Warning,
                    )
            if self.dlg.lineEdit_paiveg.text():
                if (
                    np.abs(
                        float(self.dlg.lineEdit_paiveg.text())
                        - data[2]
                        - data[3]
                    )
                    > 0.01
                ):
                    self.iface.messageBar().pushMessage(
                        "Non-consistency warning",
                        "A relatively large difference in "
                        "vegetation fraction between the canopy DSM and the landcover grid was found: "
                        + str(
                            float(self.dlg.lineEdit_paiveg.text())
                            - data[2]
                            - data[3]
                        ),
                        level=Qgis.MessageLevel.Warning,
                    )

    # def import_initial(self):
    #     self.fileDialogInit.open()
    #     result = self.fileDialogInit.exec_()
    #     if result == 1:
    #         self.folderPathInit = self.fileDialogInit.selectedFiles()
    #         nml = f90nml.read(self.folderPathInit[0])
    #         # dayssincerain = nml['initialconditions']['dayssincerain']
    #         # dailymeantemperature = nml['initialconditions']['temp_c0']
    #         # self.dlg.DaysSinceRain.setText(str(dayssincerain))
    #         # self.dlg.DailyMeanT.setText(str(dailymeantemperature))
    #         self.dlg.comboBoxLeafCycle.setCurrentIndex(1)

    # def export_initial(self):
    #     outputfile = self.fileDialog.getSaveFileName(None, "Save As:", None, "Namelist (*.nml)")
    #     # self.fileDialogInit.open()
    #     # result = self.fileDialogInit.exec_()
    #     if outputfile:
    #         self.folderPathInit = outputfile
    #         self.write_to_init(self.model_dir + '/BaseFiles/InitialConditionsKc_2012.nml', self.folderPathInit)

    def set_default_settings(self):

        with open(self.supylib + "/sample_data/sample_config.yml", "r") as f:
            yaml_dict = yaml.load(f, Loader=yaml.SafeLoader)

        land_cover = yaml_dict["sites"][0]["properties"]["land_cover"]

        self.dlg.lineEdit_YYYY.setText(str(2012))  # response to issue #655
        self.dlg.pai_paved.setText(str(land_cover["paved"]["sfr"]["value"]))
        self.dlg.pai_build.setText(str(land_cover["bldgs"]["sfr"]["value"]))
        self.dlg.pai_evergreen.setText(
            str(land_cover["evetr"]["sfr"]["value"])
        )
        self.dlg.pai_decid.setText(str(land_cover["dectr"]["sfr"]["value"]))
        self.dlg.pai_grass.setText(str(land_cover["grass"]["sfr"]["value"]))
        self.dlg.pai_baresoil.setText(str(land_cover["bsoil"]["sfr"]["value"]))
        self.dlg.pai_water.setText(str(land_cover["water"]["sfr"]["value"]))
        self.dlg.lineEdit_zHBuild.setText(
            # 2020a: +4 cols from 20
            str(land_cover["bldgs"]["bldgh"]["value"])
        )
        self.dlg.lineEdit_faiBuild.setText(
            str(land_cover["bldgs"]["faibldg"]["value"])
        )
        self.dlg.lineEdit_paiBuild.setText(
            str(land_cover["bldgs"]["sfr"]["value"])
        )
        self.dlg.lineEdit_zHveg.setText(
            str(
                (
                    land_cover["evetr"]["height_evergreen_tree"]["value"]
                    + land_cover["dectr"]["height_deciduous_tree"]["value"]
                )
                / 2
            )
        )
        self.dlg.lineEdit_faiveg.setText(
            str(
                (
                    land_cover["evetr"]["fai_evergreen_tree"]["value"]
                    + land_cover["dectr"]["fai_deciduous_tree"]["value"]
                )
                / 2
            )
        )
        self.dlg.lineEdit_paiveg.setText(
            str(
                (
                    land_cover["evetr"]["sfr"]["value"]
                    + land_cover["dectr"]["sfr"]["value"]
                )
            )
        )
        self.dlg.Latitude.setText(
            str(yaml_dict["sites"][0]["properties"]["lat"]["value"])
        )
        self.dlg.Longitude.setText(
            str(yaml_dict["sites"][0]["properties"]["lng"]["value"])
        )
        self.dlg.PopDensNight.setText(
            str(
                yaml_dict["sites"][0]["properties"]["anthropogenic_emissions"][
                    "heat"
                ]["popdensnighttime"]
            )
        )
        self.dlg.Height.setText(
            str(yaml_dict["sites"][0]["properties"]["z"]["value"])
        )
        self.dlg.comboBoxLeafCycle.setCurrentIndex(1)

        self.dlg.UTC.setText("0")

        self.dlg.textInputMetdata.setText(
            self.supylib + "/sample_data/Kc_2012_data_60.txt"
        )  # response to issue #655
        self.dlg.textOutput.setText(self.model_dir + "/Output/")
        self.dlg.spinBoxSoilMoisture.setValue(100)

        self.dlg.runButton.setEnabled(True)

    def start_progress(self):

        try:
            pass
        except ImportError:
            self.iface.messageBar().pushMessage(
                "Unable to import Matplotlib module. Plots will not be produced",
                "Visit UMEP webpage for installation instructions.",
                level=Qgis.MessageLevel.Warning,
            )
        # Checking consistency between fractions
        if (
            np.abs(
                float(self.dlg.pai_build.text())
                - float(self.dlg.lineEdit_paiBuild.text())
            )
            > 0.05
        ):
            QMessageBox.critical(
                self.dlg,
                "Non-consistency Error",
                "A relatively large difference in "
                "building fraction between the DSM and the landcover grid was found: "
                + str(
                    float(self.dlg.pai_build.text())
                    - float(self.dlg.lineEdit_paiBuild.text())
                ),
            )
            return
        if (
            np.abs(
                float(self.dlg.pai_decid.text())
                + float(self.dlg.pai_evergreen.text())
                - float(self.dlg.lineEdit_paiveg.text())
            )
            > 0.05
        ):
            QMessageBox.critical(
                self.dlg,
                "Non-consistency Error",
                "A relatively large difference in "
                "tree fraction between the Vegetation DSM and the landcover grid was found: "
                + str(
                    float(self.dlg.pai_decid.text())
                    + float(self.dlg.pai_evergreen.text())
                    - float(self.dlg.lineEdit_paiveg.text())
                ),
            )
            return

        # Response to issue #617
        try:
            shutil.rmtree(self.model_dir + "/Output")
        except FileNotFoundError:
            logging.getLogger(__name__).debug(
                "Output directory does not exist."
            )
        except OSError as e:
            logging.getLogger(__name__).warning(
                "Could not remove Output directory: %s", e
    )

        # Getting values from GUI
        YYYY = self.dlg.lineEdit_YYYY.text()
        pai_paved = self.dlg.pai_paved.text()
        pai_build = self.dlg.pai_build.text()
        pai_evergreen = self.dlg.pai_evergreen.text()
        pai_decid = self.dlg.pai_decid.text()
        pai_grass = self.dlg.pai_grass.text()
        pai_baresoil = self.dlg.pai_baresoil.text()
        pai_water = self.dlg.pai_water.text()
        zHBuild = self.dlg.lineEdit_zHBuild.text()
        faiBuild = float(self.dlg.lineEdit_faiBuild.text())
        paiBuild = self.dlg.lineEdit_paiBuild.text()
        zHveg = self.dlg.lineEdit_zHveg.text()
        faiveg = float(self.dlg.lineEdit_faiveg.text())
        paiveg = self.dlg.lineEdit_paiveg.text()
        lat = self.dlg.Latitude.text()
        lon = self.dlg.Longitude.text()
        popdens = float(self.dlg.PopDensNight.text())
        filecode = self.dlg.FileCode.text()
        utc = self.dlg.UTC.text()
        z = self.dlg.Height.text()

        # Checking LC fractions = 1
        LCtest = (
            float(pai_paved)
            + float(pai_build)
            + float(pai_evergreen)
            + float(pai_decid)
            + float(pai_grass)
            + float(pai_baresoil)
            + float(pai_water)
        )
        if np.abs(LCtest - 1.0) > 0.03:
            QMessageBox.critical(
                self.dlg,
                "Non-consistency Error",
                "Sum of Land cover fraction is too far (3 %) from 1"
                " (" + str(LCtest) + ")",
            )
            return

        # adjust lc to 1 (work around)
        arr = np.array(
            [
                float(pai_paved),
                float(pai_build),
                float(pai_evergreen),
                float(pai_decid),
                float(pai_grass),
                float(pai_baresoil),
                float(pai_water),
            ]
        )
        if LCtest != 1.0:
            diff = LCtest - 1.0
            print(diff)
            maxnumber = max(arr)
            index = 0
            for x in range(0, len(arr)):
                if maxnumber == arr[x]:
                    arr[x] -= diff
                    break
                index = index + 1

            if index == 0:
                pai_paved = arr[index]
            if index == 1:
                pai_build = arr[index]
            if index == 2:
                pai_evergreen = arr[index]
            if index == 3:
                pai_decid = arr[index]
            if index == 4:
                pai_grass = arr[index]
            if index == 5:
                pai_baresoil = arr[index]
            if index == 6:
                pai_water = arr[index]

        with open(self.supylib + "/sample_data/sample_config.yml", "r") as f:
            yaml_dict = yaml.load(f, Loader=yaml.SafeLoader)

        # land_cover = yaml_dict['sites'][0]['properties']['land_cover']

        # self.dlg.lineEdit_YYYY.setText(str(2012)) #response to issue #655
        # self.dlg.pai_paved.setText(str(land_cover['paved']['sfr']['value']))
        # self.dlg.pai_build.setText(str(land_cover['bldgs']['sfr']['value']))
        # self.dlg.pai_evergreen.setText(str(land_cover['evetr']['sfr']['value']))
        # self.dlg.pai_decid.setText(str(land_cover['dectr']['sfr']['value']))
        # self.dlg.pai_grass.setText(str(land_cover['grass']['sfr']['value']))
        # self.dlg.pai_baresoil.setText(str(land_cover['bsoil']['sfr']['value']))
        # self.dlg.pai_water.setText(str(land_cover['water']['sfr']['value']))
        # self.dlg.lineEdit_zHBuild.setText(str(land_cover['bldgs']['bldgh']['value'])) #2020a: +4 cols from 20
        # self.dlg.lineEdit_faiBuild.setText(str(land_cover['bldgs']['faibldg']['value']))
        # self.dlg.lineEdit_paiBuild.setText(str(land_cover['bldgs']['sfr']['value']))
        # self.dlg.lineEdit_zHveg.setText(str((land_cover['evetr']['height_evergreen_tree']['value'] + land_cover['dectr']['height_deciduous_tree']['value']) / 2))
        # self.dlg.lineEdit_faiveg.setText(str((land_cover['evetr']['faievetree']['value'] + land_cover['dectr']['fai_deciduous_tree']['value']) / 2))
        # self.dlg.lineEdit_paiveg.setText(str((land_cover['evetr']['sfr']['value'] + land_cover['dectr']['sfr']['value'])))
        # self.dlg.Latitude.setText(str(yaml_dict['sites'][0]['properties']['lat']['value']))
        # self.dlg.Longitude.setText(str(yaml_dict['sites'][0]['properties']['lng']['value']))
        # self.dlg.PopDensNight.setText(str(yaml_dict['sites'][0]['properties']['anthropogenic_emissions']['heat']['popdensnighttime']))
        # self.dlg.Height.setText(str(yaml_dict['sites'][0]['properties']['z']['value']))
        # self.dlg.comboBoxLeafCycle.setCurrentIndex(1)

        # newdata[1] = YYYY
        yaml_dict["sites"][0]["properties"]["lat"]["value"] = float(lat)
        yaml_dict["sites"][0]["properties"]["lng"]["value"] = float(lon)
        yaml_dict["sites"][0]["properties"]["timezone"]["value"] = int(utc)
        yaml_dict["sites"][0]["properties"]["z"]["value"] = float(z)
        yaml_dict["sites"][0]["properties"]["land_cover"]["paved"]["sfr"][
            "value"
        ] = float(pai_paved)
        yaml_dict["sites"][0]["properties"]["land_cover"]["bldgs"]["sfr"][
            "value"
        ] = float(pai_build)
        yaml_dict["sites"][0]["properties"]["land_cover"]["evetr"]["sfr"][
            "value"
        ] = float(pai_evergreen)
        yaml_dict["sites"][0]["properties"]["land_cover"]["dectr"]["sfr"][
            "value"
        ] = float(pai_decid)
        yaml_dict["sites"][0]["properties"]["land_cover"]["grass"]["sfr"][
            "value"
        ] = float(pai_grass)
        yaml_dict["sites"][0]["properties"]["land_cover"]["bsoil"]["sfr"][
            "value"
        ] = float(pai_baresoil)
        yaml_dict["sites"][0]["properties"]["land_cover"]["water"]["sfr"][
            "value"
        ] = float(pai_water)
        yaml_dict["sites"][0]["properties"]["land_cover"]["bldgs"]["bldgh"][
            "value"
        ] = float(
            zHBuild
        )  # old 23
        yaml_dict["sites"][0]["properties"]["land_cover"]["evetr"]["height_evergreen_tree"][
            "value"
        ] = float(zHveg)
        yaml_dict["sites"][0]["properties"]["land_cover"]["dectr"]["height_deciduous_tree"][
            "value"
        ] = float(zHveg)
        yaml_dict["sites"][0]["properties"]["land_cover"]["bldgs"]["faibldg"][
            "value"
        ] = float(
            faiBuild
        )  # old28
        yaml_dict["sites"][0]["properties"]["land_cover"]["evetr"][
            "fai_evergreen_tree"
        ]["value"] = float(faiveg)
        yaml_dict["sites"][0]["properties"]["land_cover"]["dectr"][
            "fai_deciduous_tree"
        ]["value"] = float(faiveg)
        yaml_dict["sites"][0]["properties"]["anthropogenic_emissions"]["heat"][
            "popdensnighttime"
        ] = float(popdens)
        yaml_dict["sites"][0]["properties"]["anthropogenic_emissions"]["heat"][
            "popdensdaytime"
        ]["working_day"] = float(popdens)
        yaml_dict["sites"][0]["properties"]["anthropogenic_emissions"]["heat"][
            "popdensdaytime"
        ]["holiday"] = float(popdens)

        if faiBuild == -999.0 or faiveg == -999.0:
            yaml_dict["model"]["physics"]["roughness_length_momentum"] = "alternative"

        # Plots or not
        if self.dlg.checkBoxPlots.isChecked():
            plot = 1
        else:
            plot = 0

        plotnml = f90nml.read(self.model_dir + "/plot.nml")
        plotnml["plot"]["plotbasic"] = plot
        plotnml["plot"]["plotmonthlystat"] = plot
        # plotnml['plot']['plotforcing'] = plotforcing
        plotnml.write(self.model_dir + "/plot.nml", force=True)

        inmetfile = self.dlg.textInputMetdata.text()
        outfolder = self.dlg.textOutput.text()

        resolutionfilesin = get_resolution_from_umep_forcing(inmetfile)

        runmetfile = (
            self.model_dir
            + "/Input/"
            + str(filecode)
            + "_"
            + self.dlg.lineEdit_YYYY.text()
            + "_data_"
            + str(int(resolutionfilesin / 60))
            + ".txt"
        )

        try:
            shutil.copy(inmetfile, runmetfile)
        except:
            os.remove(inmetfile)
            shutil.copy(inmetfile, runmetfile)

        yaml_dict["model"]["control"]["forcing"]["file"]["value"] = runmetfile

        # response to issue #198
        with open(runmetfile, "r") as file:
            first_line = file.readline()
            first_line = file.readline()
            split = first_line.split()
            if (
                int(split[1]) == 1
                and int(split[2]) == 0
                and int(split[3]) == 0
            ):
                QMessageBox.critical(
                    self.dlg,
                    "Error in Meteorological file",
                    "First line of meteorological data is not representing chosen year but year before.",
                )
                return

        LeafCycle = self.dlg.comboBoxLeafCycle.currentIndex()
        SoilMoisture = self.dlg.spinBoxSoilMoisture.value()
        moist = int(SoilMoisture * 1.5)

        initial_states = leaf_cycle_dict[LeafCycle]

        surf = "evetr"
        yaml_dict["sites"][0]["initial_states"][surf]["alb_id"] = (
            initial_states["albEveTr0"]
        )
        yaml_dict["sites"][0]["initial_states"][surf]["lai_id"] = (
            initial_states["laiinitialevetr"]
        )
        yaml_dict["sites"][0]["initial_states"][surf]["gdd_id"] = (
            initial_states["gdd_1_0"]
        )
        yaml_dict["sites"][0]["initial_states"][surf]["sdd_id"] = (
            initial_states["gdd_2_0"]
        )
        surf = "dectr"
        yaml_dict["sites"][0]["initial_states"][surf]["alb_id"] = (
            initial_states["albDecTr0"]
        )
        yaml_dict["sites"][0]["initial_states"][surf]["lai_id"] = (
            initial_states["laiinitialdectr"]
        )
        yaml_dict["sites"][0]["initial_states"][surf]["gdd_id"] = (
            initial_states["gdd_1_0"]
        )
        yaml_dict["sites"][0]["initial_states"][surf]["sdd_id"] = (
            initial_states["gdd_2_0"]
        )
        yaml_dict["sites"][0]["initial_states"][surf]["porosity_id"] = initial_states["porosity0"]
        yaml_dict["sites"][0]["initial_states"][surf]["decidcap_id"] = initial_states["decidCap0"]
        surf = "grass"
        yaml_dict["sites"][0]["initial_states"][surf]["alb_id"] = (
            initial_states["albGrass0"]
        )
        yaml_dict["sites"][0]["initial_states"][surf]["lai_id"] = (
            initial_states["laiinitialgrass"]
        )
        yaml_dict["sites"][0]["initial_states"][surf]["gdd_id"] = (
            initial_states["gdd_1_0"]
        )
        yaml_dict["sites"][0]["initial_states"][surf]["sdd_id"] = (
            initial_states["gdd_2_0"]
        )

        yaml_dict["model"]["control"]["output"]["dir"] = outfolder
        yaml_dict["sites"][0]["name"] = filecode

        with open(
            self.model_dir + f"/Input/{filecode}_suews_simple.yml", "w"
        ) as file:
            yaml.dump(yaml_dict, file, sort_keys=False)

        # TODO Set moisture
        # for surf in ['paved', 'bldgs', 'evetr', 'dectr', 'grass','bsoil','water']:
        #      yaml_dict['sites'][0]['initial_states'][surf][f'']

        # TODO: Put suews in a worker or a QgsTask. Task is working but no correct message when model is finished.
        # self.startWorker(self.iface, self.model_dir, self.dlg)

        # suews_wrapper.wrapper(self.model_dir, self.iface, year=YYYY)
        if (
            QMessageBox.question(
                None,
                "Model information",
                "Model run will now start. "
                "QGIS might freeze during calculation."
                "\r\n"
                "\r\n"
                "This will hopefully be fixed in future versions."
                "\r\n"
                "\r\n"
                "Do you want to contiune?",
                QMessageBox.StandardButton.Ok
                | QMessageBox.StandardButton.Cancel,
            )
            == QMessageBox.StandardButton.Ok
        ):
            # self.iface.mainWindow()
            suews_wrapper.wrapper(
                self.model_dir, plot, filecode
            )  # For testing
            # time.sleep(0.5)
            try:

                # suews_wrapper.wrapper(self.model_dir, plot, filecode)

                QMessageBox.information(
                    None, "Model run successful", "Model run finished"
                )

                # copy yml-file to output folder
                shutil.copy(
                    self.model_dir + f"/Input/{filecode}_suews_simple.yml",
                    # issue 782
                    outfolder + f"{filecode}_suews_simple.yml",
                )

            except Exception as e:
                QMessageBox.critical(
                    self.dlg,
                    "An error occurred",
                    str(e) + "\r\n\r\n"
                    "Check also: "
                    + str(list(Path.cwd().glob("SuPy.log"))[0])
                    + "\r\n\r\n"
                    "Please report any errors to https://github.com/UMEP-dev/UMEP/issues",
                )
                return

        else:
            QMessageBox.critical(
                self.iface.mainWindow(),
                "Model termination",
                "Model calculation cancelled",
            )
            return

    def help(self):
        url = (
            "http://umep-docs.readthedocs.io/en/latest/processor/Urban%20Energy%20Balance%20Urban%20Energy%20"
            "Balance%20(SUEWS,%20simple).html"
        )
        webbrowser.open_new_tab(url)

    # def write_to_init(self, initfilein, initfileout):
    #     LeafCycle = self.dlg.comboBoxLeafCycle.currentIndex()
    #     SoilMoisture = self.dlg.spinBoxSoilMoisture.value()
    #     moist = int(SoilMoisture * 1.5)

    #     nml = f90nml.read(initfilein)

    #     nml['initialconditions']['soilstorepavedstate'] = moist
    #     nml['initialconditions']['soilstorebldgsstate'] = moist
    #     nml['initialconditions']['soilstoreevetrstate'] = moist
    #     nml['initialconditions']['soilstoredectrstate'] = moist
    #     nml['initialconditions']['soilstoregrassstate'] = moist
    #     nml['initialconditions']['soilstorebsoilstate'] = moist

    #     if not (LeafCycle == 1 or LeafCycle == 5):
    #         self.iface.messageBar().pushMessage("Warning", "A transition period between Winter and Summer has been "
    #                                                        "choosen. Preferably start the model run during Winter or "
    #                                                        "Summer.", level=Qgis.Warning)

    #     # Based on London data
    #     if LeafCycle == 1:  # Winter
    #         nml['initialconditions']['gdd_1_0'] = 0
    #         nml['initialconditions']['gdd_2_0'] = -450
    #         nml['initialconditions']['laiinitialevetr'] = 4
    #         nml['initialconditions']['laiinitialdectr'] = 1
    #         nml['initialconditions']['laiinitialgrass'] = 1.6
    #         nml['initialconditions']['albEveTr0'] = 0.10
    #         nml['initialconditions']['albDecTr0'] = 0.12
    #         nml['initialconditions']['albGrass0'] = 0.18
    #         nml['initialconditions']['decidCap0'] = 0.3
    #         nml['initialconditions']['porosity0'] = 0.2
    #     elif LeafCycle == 2:
    #         nml['initialconditions']['gdd_1_0'] = 50
    #         nml['initialconditions']['gdd_2_0'] = -400
    #         nml['initialconditions']['laiinitialevetr'] = 4.2
    #         nml['initialconditions']['laiinitialdectr'] = 2.0
    #         nml['initialconditions']['laiinitialgrass'] = 2.6
    #         nml['initialconditions']['albEveTr0'] = 0.10
    #         nml['initialconditions']['albDecTr0'] = 0.12
    #         nml['initialconditions']['albGrass0'] = 0.18
    #         nml['initialconditions']['decidCap0'] = 0.4
    #         nml['initialconditions']['porosity0'] = 0.3
    #     elif LeafCycle == 3:
    #         nml['initialconditions']['gdd_1_0'] = 150
    #         nml['initialconditions']['gdd_2_0'] = -300
    #         nml['initialconditions']['laiinitialevetr'] = 4.6
    #         nml['initialconditions']['laiinitialdectr'] = 3.0
    #         nml['initialconditions']['laiinitialgrass'] = 3.6
    #         nml['initialconditions']['albEveTr0'] = 0.10
    #         nml['initialconditions']['albDecTr0'] = 0.12
    #         nml['initialconditions']['albGrass0'] = 0.18
    #         nml['initialconditions']['decidCap0'] = 0.6
    #         nml['initialconditions']['porosity0'] = 0.5
    #     elif LeafCycle == 4:
    #         nml['initialconditions']['gdd_1_0'] = 225
    #         nml['initialconditions']['gdd_2_0'] = -150
    #         nml['initialconditions']['laiinitialevetr'] = 4.9
    #         nml['initialconditions']['laiinitialdectr'] = 4.5
    #         nml['initialconditions']['laiinitialgrass'] = 4.6
    #         nml['initialconditions']['albEveTr0'] = 0.10
    #         nml['initialconditions']['albDecTr0'] = 0.12
    #         nml['initialconditions']['albGrass0'] = 0.18
    #         nml['initialconditions']['decidCap0'] = 0.8
    #         nml['initialconditions']['porosity0'] = 0.6
    #     elif LeafCycle == 5:  # Summer
    #         nml['initialconditions']['gdd_1_0'] = 300
    #         nml['initialconditions']['gdd_2_0'] = 0
    #         nml['initialconditions']['laiinitialevetr'] = 5.1
    #         nml['initialconditions']['laiinitialdectr'] = 5.5
    #         nml['initialconditions']['laiinitialgrass'] = 5.9
    #         nml['initialconditions']['albEveTr0'] = 0.10
    #         nml['initialconditions']['albDecTr0'] = 0.12
    #         nml['initialconditions']['albGrass0'] = 0.18
    #         nml['initialconditions']['decidCap0'] = 0.8
    #         nml['initialconditions']['porosity0'] = 0.6
    #     elif LeafCycle == 6:
    #         nml['initialconditions']['gdd_1_0'] = 225
    #         nml['initialconditions']['gdd_2_0'] = -150
    #         nml['initialconditions']['laiinitialevetr'] = 4.9
    #         nml['initialconditions']['laiinitialdectr'] = 4, 5
    #         nml['initialconditions']['laiinitialgrass'] = 4.6
    #         nml['initialconditions']['albEveTr0'] = 0.10
    #         nml['initialconditions']['albDecTr0'] = 0.12
    #         nml['initialconditions']['albGrass0'] = 0.18
    #         nml['initialconditions']['decidCap0'] = 0.8
    #         nml['initialconditions']['porosity0'] = 0.5
    #     elif LeafCycle == 7:
    #         nml['initialconditions']['gdd_1_0'] = 150
    #         nml['initialconditions']['gdd_2_0'] = -300
    #         nml['initialconditions']['laiinitialevetr'] = 4.6
    #         nml['initialconditions']['laiinitialdectr'] = 3.0
    #         nml['initialconditions']['laiinitialgrass'] = 3.6
    #         nml['initialconditions']['albEveTr0'] = 0.10
    #         nml['initialconditions']['albDecTr0'] = 0.12
    #         nml['initialconditions']['albGrass0'] = 0.18
    #         nml['initialconditions']['decidCap0'] = 0.5
    #         nml['initialconditions']['porosity0'] = 0.4
    #     elif LeafCycle == 8:  # Late Autumn
    #         nml['initialconditions']['gdd_1_0'] = 50
    #         nml['initialconditions']['gdd_2_0'] = -400
    #         nml['initialconditions']['laiinitialevetr'] = 4.2
    #         nml['initialconditions']['laiinitialdectr'] = 2.0
    #         nml['initialconditions']['laiinitialgrass'] = 2.6
    #         nml['initialconditions']['albEveTr0'] = 0.10
    #         nml['initialconditions']['albDecTr0'] = 0.12
    #         nml['initialconditions']['albGrass0'] = 0.18
    #         nml['initialconditions']['decidCap0'] = 0.4
    #         nml['initialconditions']['porosity0'] = 0.2

    #     nml.write(initfileout, force=True)
