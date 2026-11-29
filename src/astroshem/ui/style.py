DARK_STYLE = """
QWidget {
    background-color: #111828;
    color: #edf0f8;
    font-family: 'Segoe UI';
    font-size: 10pt;
}
QLabel#chartTitle, QLabel#subjectsTitle, QLabel#transitsTitle { font-size: 28px; font-weight: 650; }
QLabel#chartTime { font-size: 14px; font-weight: 600; }
QLabel#sectionLabel { font-weight: 650; color: #e4c58f; }
QLabel#mutedLabel, QLabel#chartLocation { color: #a8b5cf; }
QLabel#errorLabel, QLabel#subjectLibraryError, QLabel#transitError {
    color: #ffd1d7;
    background: #3c2333;
    border: 1px solid #71404c;
    border-radius: 6px;
    padding: 8px;
}
QPushButton, QLineEdit, QDoubleSpinBox {
    border: 1px solid #435574;
    border-radius: 6px;
    background: #19253b;
    padding: 5px 10px;
    min-height: 22px;
}
QPushButton:hover { background: #263753; }
QPushButton#deleteSubject { padding: 2px 10px; }
QPushButton#subjectTagChip { background: #25324b; padding: 3px 8px; min-height: 18px; }
QPushButton#subjectTagChip:hover { background: #425374; }
QPlainTextEdit {
    background: #19253b;
    border: 1px solid #435574;
    border-radius: 6px;
    padding: 5px;
}
QWidget#subjectMetadataPreview, QWidget#subjectMetadataPreview QLabel { background: transparent; }
QToolButton#showSubjectMetadata {
    background: #19253b;
    border: 1px solid #435574;
    border-radius: 5px;
}
QToolButton#showSubjectMetadata:hover { background: #263753; }
QToolButton#showSubjectMetadata:focus, QPlainTextEdit:focus { border-color: #edc683; }
QWidget#navigationSidebar {
    background: #151f32;
    border-right: 1px solid #334361;
}
QLabel#navigationBrand {
    background: transparent;
    font-size: 16px;
    font-weight: 650;
}
QPushButton#navigationToggle, QPushButton[navigationDestination="true"] {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 0 8px;
    text-align: left;
}
QPushButton#navigationToggle:hover, QPushButton[navigationDestination="true"]:hover {
    background: #263753;
}
QPushButton[navigationDestination="true"]:checked {
    background: #25324b;
    color: #f1d29e;
}
QPushButton#navigationToggle:focus, QPushButton[navigationDestination="true"]:focus {
    background: #425374;
    border-color: transparent;
}
QMenu { border: 1px solid #435574; padding: 4px; }
QMenu::item { padding: 6px 18px; }
QMenu::item:selected { background: #425374; }
QTableWidget#subjectsTable QHeaderView::section, QTableWidget#transitAspects QHeaderView::section {
    background: #19243a;
    color: #edf0f8;
    border: 0;
    border-bottom: 1px solid #334361;
    padding: 7px;
}
QPushButton#nowButton, QPushButton#calculateTransits:enabled {
    background: #dfbc82;
    color: #141726;
    border-color: #dfbc82;
    font-weight: 650;
    min-width: 48px;
}
QPushButton#nowButton:hover, QPushButton#calculateTransits:enabled:hover { background: #f2cf98; }
QPushButton:focus, QLineEdit:focus, QDoubleSpinBox:focus {
    border-color: #edc683;
}
QCheckBox { spacing: 7px; }
QSplitter::handle { background: #111828; width: 12px; }
QTabWidget::pane {
    border: 1px solid #334361;
    border-radius: 6px;
}
QTabBar::tab {
    background: #172135;
    color: #a8b5cf;
    border: 1px solid #334361;
    padding: 8px 15px;
    margin-right: 4px;
}
QTabBar::tab:selected {
    color: #f1d29e;
    background: #25324b;
    border-bottom: 2px solid #e0b77c;
}
QTableWidget, QTreeWidget#shemAngelList {
    border: 1px solid #334361;
    border-radius: 4px;
    background: #141e31;
    alternate-background-color: #19243a;
    selection-background-color: #425374;
    selection-color: #fff1d8;
}
QLabel#angelDetails { background: #19243a; border-left: 2px solid #435574; }
QToolTip {
    background: #263753;
    border: 1px solid #63799e;
    color: #eef3ff;
    padding: 4px;
}
"""
