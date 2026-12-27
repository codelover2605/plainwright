"""Do what an act sentence asks.

action_performer.py  ActionPerformer: from every act verb to the code that does it. Start here
field_writer.py      FieldWriter: type, append and clear, and check that the field kept it
option_picker.py     OptionPicker: native and custom dropdowns
page_actions.py      PageActions: keys, scrolling and moving between pages
key_names.py         KeyNames: what an author calls a key
"""

from plainwright.engine.page.actions.action_performer import ActionPerformer

__all__ = ["ActionPerformer"]
