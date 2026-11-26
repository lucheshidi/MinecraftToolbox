# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'task_manager.ui'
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
from PySide6.QtWidgets import (QApplication, QScrollArea, QSizePolicy, QVBoxLayout,
    QWidget)

from qfluentwidgets import (BodyLabel, TitleLabel)

class Ui_TaskManager(object):
    def setupUi(self, TaskManager):
        if not TaskManager.objectName():
            TaskManager.setObjectName(u"TaskManager")
        TaskManager.resize(700, 420)
        self.verticalLayout = QVBoxLayout(TaskManager)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.title_label = TitleLabel(TaskManager)
        self.title_label.setObjectName(u"title_label")

        self.verticalLayout.addWidget(self.title_label)

        self.no_tasks_label = BodyLabel(TaskManager)
        self.no_tasks_label.setObjectName(u"no_tasks_label")
        self.no_tasks_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.verticalLayout.addWidget(self.no_tasks_label)

        self.task_scroll_area = QScrollArea(TaskManager)
        self.task_scroll_area.setObjectName(u"task_scroll_area")
        self.task_scroll_area.setWidgetResizable(True)
        self.task_list_container = QWidget()
        self.task_list_container.setObjectName(u"task_list_container")
        self.task_list_container.setGeometry(QRect(0, 0, 680, 320))
        self.task_list_layout = QVBoxLayout(self.task_list_container)
        self.task_list_layout.setObjectName(u"task_list_layout")
        self.task_scroll_area.setWidget(self.task_list_container)

        self.verticalLayout.addWidget(self.task_scroll_area)


        self.retranslateUi(TaskManager)

        QMetaObject.connectSlotsByName(TaskManager)
    # setupUi

    def retranslateUi(self, TaskManager):
        self.title_label.setText(QCoreApplication.translate("TaskManager", u"Task management", None))
        self.no_tasks_label.setText(QCoreApplication.translate("TaskManager", u"No tasks running", None))
        pass
    # retranslateUi

