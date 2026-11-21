DARK_STYLE = """
QWidget {
    background-color: #111828;
    color: #edf0f8;
    font-family: 'Segoe UI';
    font-size: 10pt;
}
QLabel#chartTitle { font-size: 28px; font-weight: 650; }
QLabel#chartTime { font-size: 14px; font-weight: 600; }
QLabel#sectionLabel { font-weight: 650; color: #e4c58f; }
QLabel#mutedLabel, QLabel#chartLocation { color: #a8b5cf; }
QLabel#errorLabel {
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
QPushButton#nowButton {
    background: #dfbc82;
    color: #141726;
    border-color: #dfbc82;
    font-weight: 650;
    min-width: 48px;
}
QPushButton#nowButton:hover { background: #f2cf98; }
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
