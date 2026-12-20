"""NEURA Tools module - 32+ registered system and control tools."""

from ..security import SecureToolbox
from .file_tools import (
    list_drives, list_dir, search_files, file_info, read_file,
    write_file, make_dir, move_file, copy_file, delete_file, open_path
)
from .system_tools import (
    open_app, run_command, system_status, open_website,
    take_screenshot, remember_preference
)
from .web_tools import ask_web, search_web, calculate, index_folder, search_my_documents
from .screen_tools import list_windows, focus_window, look_at_screen, click_on, type_text, press_keys, scroll, wait
from .report_tools import collect_sources, save_report

ALL_TOOLS = [
    list_drives, list_dir, search_files, file_info, read_file,
    write_file, make_dir, move_file, copy_file, delete_file, open_path,
    open_app, run_command, collect_sources, save_report,
    remember_preference, take_screenshot, system_status, open_website,
    search_web, ask_web, calculate, index_folder, search_my_documents,
    list_windows, focus_window, look_at_screen,
    click_on, type_text, press_keys, scroll, wait
]

__all__ = ["ALL_TOOLS"]