# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'home.ui'
##
## Created by: Qt User Interface Compiler version 6.12.0
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QApplication, QFrame, QGridLayout, QSizePolicy,
    QSpacerItem, QWidget)

from qfluentwidgets import (BodyLabel, ComboBox, PrimaryPushButton, ProgressBar,
    TitleLabel)

class Ui_Home(object):
    def setupUi(self, Home):
        if not Home.objectName():
            Home.setObjectName(u"Home")
        Home.resize(506, 300)
        self.gridLayout = QGridLayout(Home)
        self.gridLayout.setObjectName(u"gridLayout")
        self.launch_button = PrimaryPushButton(Home)
        self.launch_button.setObjectName(u"launch_button")

        self.gridLayout.addWidget(self.launch_button, 4, 1, 1, 1)

        self.titletext = TitleLabel(Home)
        self.titletext.setObjectName(u"titletext")
        self.titletext.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.gridLayout.addWidget(self.titletext, 2, 1, 1, 2)

        self.horizontalSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.gridLayout.addItem(self.horizontalSpacer, 0, 1, 1, 1)

        self.frame = QFrame(Home)
        self.frame.setObjectName(u"frame")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.frame.sizePolicy().hasHeightForWidth())
        self.frame.setSizePolicy(sizePolicy)
        self.frame.setMinimumSize(QSize(0, 0))
        self.frame.setFrameShape(QFrame.Shape.StyledPanel)
        self.frame.setFrameShadow(QFrame.Shadow.Raised)

        self.gridLayout.addWidget(self.frame, 3, 1, 1, 2)

        self.select_version = ComboBox(Home)
        self.select_version.setObjectName(u"select_version")

        self.gridLayout.addWidget(self.select_version, 4, 2, 1, 1)

        self.launch_progress = ProgressBar(Home)
        self.launch_progress.setObjectName(u"launch_progress")
        self.launch_progress.setVisible(False)

        self.gridLayout.addWidget(self.launch_progress, 5, 1, 1, 2)

        self.launch_status = BodyLabel(Home)
        self.launch_status.setObjectName(u"launch_status")

        self.gridLayout.addWidget(self.launch_status, 6, 1, 1, 2)

        self.verticalSpacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

        self.gridLayout.addItem(self.verticalSpacer, 1, 1, 1, 1)


        self.retranslateUi(Home)

        QMetaObject.connectSlotsByName(Home)
    # setupUi

    def retranslateUi(self, Home):
        Home.setWindowTitle(QCoreApplication.translate("Home", u"Minecraft Toolbox", None))
        self.launch_button.setText(QCoreApplication.translate("Home", u"Launch Game", None))
        self.titletext.setText(QCoreApplication.translate("Home", u"Welcome to Minecraft Toolbox!", None))
        self.select_version.setPlaceholderText(QCoreApplication.translate("Home", u"Select ...", None))
        self.launch_status.setText("")
    # retranslateUi

