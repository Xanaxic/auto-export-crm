"""共享 UI 组件与布局辅助。"""
from PyQt6.QtWidgets import (
    QLabel, QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QFrame,
    QTableWidget, QHeaderView, QSizePolicy,
)
from PyQt6.QtCore import Qt


def hint_label(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName("hint_label")
    lbl.setWordWrap(True)
    return lbl


def form_label(text: str, min_width: int = 80) -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName("form_label")
    lbl.setMinimumWidth(min_width)
    lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return lbl


def status_label(text: str, state: str = "muted") -> QLabel:
    """state: ok | warn | muted"""
    lbl = QLabel(text)
    lbl.setObjectName(f"status_{state}")
    return lbl


def page_scroll(inner: QWidget) -> QScrollArea:
    scroll = QScrollArea()
    scroll.setObjectName("page_scroll")
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setWidget(inner)
    return scroll


def toolbar_widget() -> QWidget:
    w = QWidget()
    w.setObjectName("toolbar")
    return w


def configure_data_table(
    table: QTableWidget,
    *,
    stretch_cols: tuple[int, ...] = (),
    fixed_cols: dict[int, int] | None = None,
    min_col_widths: dict[int, int] | None = None,
):
    """统一表格列宽策略，避免内容被截断。"""
    header = table.horizontalHeader()
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    header.setStretchLastSection(True)
    header.setMinimumSectionSize(48)

    n = table.columnCount()
    for c in range(n):
        header.setSectionResizeMode(c, QHeaderView.ResizeMode.Interactive)

    if fixed_cols:
        for col, w in fixed_cols.items():
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            table.setColumnWidth(col, w)

    for col in stretch_cols:
        header.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)

    if min_col_widths:
        for col, w in min_col_widths.items():
            table.setColumnWidth(col, max(table.columnWidth(col), w))

    table.setShowGrid(True)
    table.setWordWrap(False)
    table.verticalHeader().setDefaultSectionSize(40)


def set_table_item_with_tooltip(table: QTableWidget, row: int, col: int, text: str):
    from PyQt6.QtWidgets import QTableWidgetItem
    item = QTableWidgetItem(text or "")
    item.setToolTip(text or "")
    item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    table.setItem(row, col, item)
