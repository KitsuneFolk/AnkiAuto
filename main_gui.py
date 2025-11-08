import logging
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox, Toplevel, Button, Text, font

import anki_utils
import config
import logger_setup
import parsers

logger = logging.getLogger(__name__)

# Dark Theme Color Palette
DARK_THEME = {
    "background": "#2E2E2E",
    "foreground": "#EAEAEA",
    "widget_bg": "#3C3C3C",
    "widget_fg": "#EAEAEA",
    "accent": "#FFFFFF",  # Changed from blue to white
    "disabled_fg": "#8A8A8A",
    "border": "#555555",
    "text_bg": "#252525",
    "text_fg": "#EAEAEA",
    "text_insert": "#FFFFFF",
    "button_bg": "#555555",
    "button_fg": "#EAEAEA",
    "button_hover": "#6A6A6A",
    "progress_bar": "#007ACC",
    "progress_trough": "#3C3C3C",
    "groove_relief_bg": "#3C3C3C",
    "readonly_bg": "#383838",
    "duplicate_bg": "#4F4F4F",  # For duplicates in other decks
}


class AnkiImporterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Anki Card Importer")
        self.root.geometry("950x700")
        self.style = ttk.Style()

        # Define custom fonts
        self.title_font = font.Font(family="Helvetica", size=15, weight="bold") # Increased size
        self.label_font = font.Font(family="Arial", size=10)
        self.button_font = font.Font(family="Arial", size=10, weight="bold")
        self.text_font = font.Font(family="Arial", size=10)

        # Apply the dark theme
        self.setup_dark_theme()

        main_frame = ttk.Frame(root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        self.main_frame = main_frame

        self.panes_by_deck_name = {}

        self.passive_pane = self.create_input_pane(main_frame, "Passive Cards", self.start_passive_import)
        self.passive_pane.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10), pady=10) # Added pady
        self.panes_by_deck_name[config.PASSIVE_DECK_NAME] = self.passive_pane

        self.active_pane = self.create_input_pane(main_frame, "Active Cards", self.start_active_import)
        self.active_pane.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 0), pady=10) # Added pady
        self.panes_by_deck_name[config.ACTIVE_DECK_NAME] = self.active_pane

        self.import_queue = queue.Queue()
        self.process_import_queue()

    def setup_dark_theme(self):
        self.root.config(bg=DARK_THEME["background"])
        self.style.theme_use('clam')

        # General widget styling
        self.style.configure('.',
                             background=DARK_THEME["background"],
                             foreground=DARK_THEME["foreground"],
                             fieldbackground=DARK_THEME["widget_bg"],
                             selectbackground=DARK_THEME["accent"],
                             selectforeground=DARK_THEME["foreground"])

        # Frame and LabelFrame
        self.style.configure("TFrame", background=DARK_THEME["background"])
        self.style.configure("TLabelFrame",
                             background=DARK_THEME["background"],
                             foreground=DARK_THEME["foreground"],
                             bordercolor=DARK_THEME["border"],
                             relief='solid',
                             borderwidth=1)
        self.style.configure("TLabelFrame.Label",
                             background=DARK_THEME["background"],
                             foreground=DARK_THEME["accent"],
                             font=self.title_font,
                             padding=(0, 5))

        # Button
        self.style.configure("TButton",
                             background=DARK_THEME["button_bg"],
                             foreground=DARK_THEME["button_fg"],
                             bordercolor=DARK_THEME["border"],
                             font=self.button_font,
                             padding=5,
                             relief='raised')
        self.style.map("TButton",
                       background=[('active', DARK_THEME["button_hover"]), ('disabled', DARK_THEME["widget_bg"])],
                       foreground=[('disabled', DARK_THEME["disabled_fg"])])

        # Progress bar
        self.style.configure("TProgressbar",
                             background=DARK_THEME["progress_bar"],
                             troughcolor=DARK_THEME["progress_trough"],
                             bordercolor=DARK_THEME["border"],
                             thickness=20)

        # Labels
        self.style.configure("TLabel",
                             background=DARK_THEME["background"],
                             foreground=DARK_THEME["foreground"],
                             font=self.label_font)
        self.style.configure("Progress.TLabel",
                             background=DARK_THEME["background"],
                             foreground=DARK_THEME["accent"],
                             font=self.label_font)

        # Scrollbar
        self.style.configure("TScrollbar",
                             background=DARK_THEME["widget_bg"],
                             troughcolor=DARK_THEME["background"],
                             bordercolor=DARK_THEME["border"],
                             arrowcolor=DARK_THEME["foreground"],
                             relief='flat')
        self.style.map("TScrollbar",
                       background=[('active', DARK_THEME["accent"])])

        # Separator
        self.style.configure("TSeparator", background=DARK_THEME["border"])

        # Specific custom styles from original code, adapted for dark theme
        self.style.configure("Custom.TButton",
                             background=DARK_THEME["button_bg"],
                             foreground=DARK_THEME["button_fg"],
                             font=self.button_font,
                             padding=5)
        self.style.map("Custom.TButton",
                       background=[('active', DARK_THEME["button_hover"]), ('disabled', DARK_THEME["widget_bg"])],
                       foreground=[('disabled', DARK_THEME["disabled_fg"])])

        # Ensure the main frame for the panes uses the dark theme background
        # This might need to be applied to the main_frame directly if it's already created.
        # self.main_frame.config(bg=DARK_THEME["background"]) # Example of direct configuration
        self.style.configure("Duplicate.TFrame", background=DARK_THEME["duplicate_bg"])

    def create_input_pane(self, parent, title, start_command):
        pane = ttk.LabelFrame(parent, text=title)
        pane.text_widget_font = self.text_font

        text_widget = Text(pane, wrap=tk.WORD, height=15, width=45, font=self.text_font,
                           background=DARK_THEME["text_bg"],
                           foreground=DARK_THEME["text_fg"],
                           insertbackground=DARK_THEME["text_insert"],
                           selectbackground=DARK_THEME["accent"],
                           selectforeground=DARK_THEME["text_fg"],
                           relief="flat",
                           highlightthickness=1,
                           highlightcolor=DARK_THEME["border"],
                           highlightbackground=DARK_THEME["background"],
                           borderwidth=0)
        text_widget.pack(fill=tk.BOTH, expand=True, pady=(5, 10))
        pane.text_widget = text_widget

        # Frame for buttons and progress
        bottom_frame = ttk.Frame(pane)
        bottom_frame.pack(fill=tk.X, pady=(5,0))

        start_button = ttk.Button(bottom_frame, text="Start Import", command=start_command, style="Custom.TButton")
        pane.start_button = start_button
        start_button.pack(side=tk.LEFT, fill=tk.X, expand=True) # Changed from tk.RIGHT

        # Progress bar and label combined
        progress_frame = ttk.Frame(pane) # Frame to hold progress bar and label
        progress_frame.pack(fill=tk.X, pady=(5,0))

        pane.progress_bar = ttk.Progressbar(progress_frame, orient=tk.HORIZONTAL, length=100, mode='determinate')
        pane.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0,5))

        progress_label = ttk.Label(progress_frame, text="", style="Progress.TLabel") # Apply style
        pane.progress_label = progress_label
        progress_label.pack(side=tk.LEFT)


        return pane

    def start_passive_import(self):
        deck_config = next(c for c in config.PROCESSING_CONFIGS if c["deck_name"] == config.PASSIVE_DECK_NAME)
        self.launch_import_thread(deck_config, self.passive_pane)

    def start_active_import(self):
        deck_config = next(c for c in config.PROCESSING_CONFIGS if c["deck_name"] == config.ACTIVE_DECK_NAME)
        self.launch_import_thread(deck_config, self.active_pane)

    def launch_import_thread(self, deck_config, pane):
        pane.start_button.config(state=tk.DISABLED)
        raw_text = pane.text_widget.get("1.0", tk.END)
        lines = [line for line in raw_text.strip().split('\n') if line.strip()]

        if not lines:
            messagebox.showinfo("No Input", "The input box is empty.")
            pane.start_button.config(state=tk.NORMAL)
            return

        logger.info(f"Starting import for deck '{deck_config['deck_name']}' with {len(lines)} lines.")
        thread = threading.Thread(
            target=self._import_worker,
            args=(deck_config, lines, self.import_queue),
            daemon=True
        )
        thread.start()
        pane.progress_bar["value"] = 0 # Reset progress bar
        pane.progress_bar["maximum"] = 100 # Default max for stages before card processing

    def _import_worker(self, deck_config, lines, q):
        deck_name = deck_config["deck_name"]
        parser_func = getattr(parsers, deck_config["parser_func_name"])
        tag_func = deck_config["tag_generation_func"]
        total_lines = len(lines)

        try:
            q.put({"type": "progress_update", "deck_name": deck_name, "value": 5, "text": "Checking deck..."})
            if not anki_utils.ensure_deck_exists(deck_name):
                q.put({"type": "error", "deck_name": deck_name, "message": f"Could not create/find deck: {deck_name}"})
                return

            q.put({"type": "progress_update", "deck_name": deck_name, "value": 15, "text": f"Parsing {total_lines} lines..."})
            parsed_cards = []
            unparsable_lines = []
            # Update progress bar during parsing if it's a long list
            # For simplicity, we'll do a single update after parsing, but for very large lists,
            # this could be done incrementally.
            for i, line in enumerate(lines):
                front, back, tag_suffix = parser_func(line)
                if front and back:
                    parsed_cards.append({
                        "front": front, "back": back, "tags": tag_func(tag_suffix), "line": line.strip()
                    })
                else:
                    unparsable_lines.append(line)
                # q.put({"type": "progress_update", "deck_name": deck_name,
                #        "value": 15 + int(35 * (i + 1) / total_lines),  # Parsing takes up to 50% (15 to 50)
                #        "text": f"Parsing line {i+1}/{total_lines}"})


            q.put({"type": "progress_update", "deck_name": deck_name, "value": 50,
                   "text": f"Checking {len(parsed_cards)} for duplicates..."})
            all_fronts = [card["front"] for card in parsed_cards]
            existing_notes_map = anki_utils.get_info_for_existing_notes(deck_name, all_fronts)

            notes_to_add = []
            source_lines_for_notes_to_add = []
            skipped_cards = []
            notes_to_reactivate = []
            # Use a set to track fronts for this batch to prevent intra-batch duplicates
            fronts_for_bulk_add = set()

            for card in parsed_cards:
                front = card["front"]
                # Case 1: Card already exists in Anki
                if front in existing_notes_map:
                    existing_info = existing_notes_map[front]
                    duplicate_deck_name = existing_info.get("deckName")

                    # If duplicate is in the ignored deck, mark it for reactivation
                    if duplicate_deck_name == config.IGNORED_DECK_NAME:
                        logger.info(
                            f"Found duplicate of '{front}' in ignored deck. Marking for reactivation.")
                        card_data = {
                            "front": front, "back_new": card["back"],
                            "note_id": existing_info["noteId"],
                            "tags": card["tags"],
                            "target_deck": deck_name
                        }
                        notes_to_reactivate.append(card_data)
                        continue

                    # Otherwise, treat as a normal duplicate
                    card_data = {
                        "front": front, "back_new": card["back"],
                        "note_id": existing_info["noteId"],
                        "back_old": existing_info["fields"]["Back"]["value"],
                        "tags": card["tags"],
                        "deck_name": deck_name,
                        "duplicate_deck_name": duplicate_deck_name
                    }
                    skipped_cards.append(card_data)
                    continue

                # Case 2: Card is a duplicate within the input itself
                if front in fronts_for_bulk_add:
                    logger.info(f"Skipping card '{front}' as it is a duplicate within the input batch.")
                    card_data = {
                        "front": front, "back_new": card["back"],
                        "note_id": None, "back_old": "[Duplicate in this import session]"
                    }
                    skipped_cards.append(card_data)
                    continue

                # Case 3: This is a new, unique card to be added
                fronts_for_bulk_add.add(front)
                note = {
                    "deckName": deck_name, "modelName": config.MODEL_NAME,
                    "fields": {"Front": front, "Back": card["back"]},
                    "options": {"allowDuplicate": False}, "tags": card["tags"]
                }
                notes_to_add.append(note)
                source_lines_for_notes_to_add.append(card['line'])

            # Update progress before adding notes
            q.put({"type": "progress_update", "deck_name": deck_name, "value": 65,
                   "text": f"Adding {len(notes_to_add)} new cards..."})
            add_results = anki_utils.add_notes_bulk(notes_to_add)

            # Batch-reactivate notes found in the ignored deck
            q.put({"type": "progress_update", "deck_name": deck_name, "value": 85,
                   "text": f"Reactivating {len(notes_to_reactivate)} cards..."})

            reactivated_count = 0
            if notes_to_reactivate:
                # Group notes by their target deck
                notes_by_deck = {}
                for note in notes_to_reactivate:
                    deck = note["target_deck"]
                    if deck not in notes_by_deck:
                        notes_by_deck[deck] = []
                    notes_by_deck[deck].append(note)

                for target_deck, notes_in_deck in notes_by_deck.items():
                    note_ids_to_reactivate = [note["note_id"] for note in notes_in_deck]
                    query = " or ".join(f"nid:{nid}" for nid in note_ids_to_reactivate)
                    all_card_ids_response = anki_utils.find_cards(query)

                    if all_card_ids_response and all_card_ids_response.get("result"):
                        all_card_ids = all_card_ids_response["result"]

                        # Move all found cards to the target deck in one batch.
                        anki_utils.change_card_deck(all_card_ids, target_deck)

                        # Create a list of actions to update the 'Back' field for each note.
                        update_actions = [
                            {
                                "action": "updateNoteFields",
                                "params": {
                                    "note": {
                                        "id": note_data["note_id"],
                                        "fields": {"Back": note_data["back_new"]},
                                    }
                                }
                            }
                            for note_data in notes_in_deck
                        ]

                        # Execute all updates in a single 'multi' request.
                        if update_actions:
                            anki_utils.anki_request("multi", actions=update_actions)

                        # Reset all the cards in one batch.
                        anki_utils.reset_cards(all_card_ids)

                        reactivated_count += len(notes_in_deck)
                    else:
                        logger.warning(
                            f"Could not find any cards for note IDs {note_ids_to_reactivate} to reactivate in deck {target_deck}.")

            q.put({"type": "progress_update", "deck_name": deck_name, "value": 95, "text": "Finalizing..."})

            counts = {"added": 0, "skipped": len(skipped_cards), "failed": 0,
                      "unparsable": len(unparsable_lines), "reactivated": reactivated_count}
            failed_cards = []
            if add_results and add_results.get("result"):
                results_list = add_results["result"]
                counts["added"] += sum(1 for r in results_list if r is not None)
                # AnkiConnect's addNotes can return None for individual notes in a batch if they
                # fail to import (e.g., due to errors or if allowDuplicate=false and it's a
                # duplicate within the batch). This logic handles such individual failures.
                if None in results_list:
                    for i, result_id in enumerate(results_list):
                        if result_id is None:
                            counts["failed"] += 1
                            failed_note_data = notes_to_add[i]
                            original_line = source_lines_for_notes_to_add[i]
                            logger.warning(
                                f"A single card failed to add inside a batch. Front: '{failed_note_data['fields']['Front']}'. Original line: '{original_line}'")
                            failed_cards.append({"front": failed_note_data['fields']['Front'],
                                                 "back": failed_note_data['fields']['Back'], "line": original_line})

            elif notes_to_add and not (add_results and add_results.get("result")):
                anki_error = add_results.get('error',
                                             'Response was empty or malformed.') if add_results else "Connection to Anki failed."
                logger.error(f"The entire bulk 'addNotes' request failed. AnkiConnect error: {anki_error}")
                counts["failed"] = len(notes_to_add)
                failed_cards = [{"front": n["fields"]["Front"],
                                 "back": n["fields"]["Back"],
                                 "line": source_lines_for_notes_to_add[idx]}
                                for idx, n in enumerate(notes_to_add)]

            q.put({
                "type": "complete", "deck_name": deck_name, "counts": counts,
                "skipped_cards": skipped_cards, "failed_cards": failed_cards, "unparsable_lines": unparsable_lines
            })

        except Exception as e:
            logger.error(f"Unhandled exception in worker thread for deck '{deck_name}'", exc_info=True)
            q.put({"type": "error", "deck_name": deck_name,
                   "message": f"A critical error occurred: {e}\nCheck logs.txt for details."})

    def process_import_queue(self):
        try:
            msg = self.import_queue.get(block=False)

            if msg["type"] == "destroy_widget":
                widget = msg.get("widget")
                if widget and widget.winfo_exists():
                    widget.destroy()
                return

            deck_name = msg.get("deck_name")
            if not deck_name or deck_name not in self.panes_by_deck_name:
                logger.warning(f"Queue message has invalid/missing deck_name: {msg}")
                return

            pane = self.panes_by_deck_name[deck_name]

            if msg["type"] == "progress_update":
                pane.progress_label.config(text=msg["text"])
                if "value" in msg:
                    pane.progress_bar["value"] = msg["value"]
            elif msg["type"] == "complete":
                logger.info(f"Import complete for '{deck_name}'. Results: {msg['counts']}")
                pane.start_button.config(state=tk.NORMAL)
                pane.progress_label.config(text="Done!")
                pane.progress_bar["value"] = 100 # Ensure it shows full

                has_issues = msg["skipped_cards"] or msg.get("failed_cards") or msg.get("unparsable_lines")
                if has_issues:
                    ImportResultsWindow(self.root, msg, self.import_queue, self.style) # Pass style
                else:
                    summary = f"Import for '{msg['deck_name']}' complete!\n\n" + "\n".join(
                        [f"{k.capitalize()}: {v}" for k, v in msg['counts'].items()])
                    messagebox.showinfo("Import Complete", summary)
                # Consider resetting progress bar after a delay or on next action
                self.root.after(3000, lambda p=pane: self.reset_progress(p) if p.winfo_exists() else None)

            elif msg["type"] == "error":
                logger.error(f"Received error message for pane '{deck_name}': {msg['message']}")
                messagebox.showerror("Error", msg["message"])
                pane.start_button.config(state=tk.NORMAL)
                pane.progress_label.config(text="Error!")
                pane.progress_bar["value"] = 0
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self.process_import_queue)

    def reset_progress(self, pane):
        if pane.winfo_exists():
            pane.progress_label.config(text="")
            pane.progress_bar["value"] = 0


class ImportResultsWindow(Toplevel):
    def __init__(self, parent, results, action_queue, style_engine):
        super().__init__(parent)
        self.action_queue = action_queue
        self.style = style_engine
        self.title(f"Import Results for '{results['deck_name']}'")
        self.transient(parent)
        self.grab_set()
        self.geometry("850x650")
        self.config(bg=DARK_THEME["background"])

        # Use app's fonts
        self.title_font = font.Font(family="Helvetica", size=12, weight="bold")
        self.label_font = font.Font(family="Arial", size=10)
        self.button_font = font.Font(family="Arial", size=9)
        self.text_font = font.Font(family="Arial", size=10)

        main_frame = ttk.Frame(self, padding=15)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Specific styles for this window
        self.style.configure("ResultsWindow.TButton",
                             font=self.button_font,
                             padding=3,
                             background=DARK_THEME["button_bg"],
                             foreground=DARK_THEME["button_fg"])
        self.style.map("ResultsWindow.TButton",
                       background=[('active', DARK_THEME["button_hover"])])
        self.style.configure("ResultsWindow.Header.TLabel",
                             font=font.Font(family="Helvetica", size=11, weight="bold"),
                             background=DARK_THEME["background"],
                             foreground=DARK_THEME["accent"])

        counts = results['counts']
        summary_text = (
            f"Import Summary for '{results['deck_name']}':\n" +
            "\n".join([f"  - {k.capitalize()}: {v}" for k, v in counts.items()])
        )
        ttk.Label(main_frame, text=summary_text, justify=tk.LEFT, style="ResultsWindow.Header.TLabel").pack(anchor='w', pady=(0, 10))
        ttk.Separator(main_frame, orient='horizontal').pack(fill='x', pady=10)

        # Main scrollable area
        canvas_frame = ttk.Frame(main_frame)
        canvas_frame.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(canvas_frame, bg=DARK_THEME["background"], borderwidth=0, highlightthickness=0)
        scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas, padding=(10, 0))

        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        if results.get('skipped_cards'):
            skipped_outer_frame = ttk.LabelFrame(scrollable_frame, text="Skipped Cards (Duplicates)", padding=10)
            skipped_outer_frame.pack(fill=tk.X, expand=True, padx=5, pady=5)
            for card in results['skipped_cards']:
                self.create_skipped_card_frame(skipped_outer_frame, card)

        if results.get('failed_cards'):
            self.create_simple_list_frame(scrollable_frame, "Failed to Add to Anki", results['failed_cards'],
                                          lambda card: f"{card.get('line', card.get('front'))}")

        if results.get('unparsable_lines'):
            self.create_simple_list_frame(scrollable_frame, "Unparsable Lines", results['unparsable_lines'],
                                          lambda line: f"{line.strip()}")

    def create_simple_list_frame(self, parent, title, items, formatter):
        frame = ttk.LabelFrame(parent, text=title, padding=10)
        frame.pack(fill=tk.X, expand=True, padx=5, pady=(10, 5))

        text_content = "\n".join(formatter(item) for item in items)
        height = min(len(items) + 1, 8)
        text_widget = Text(frame, wrap=tk.WORD, height=height, font=self.text_font,
                           relief="flat", borderwidth=0, padx=5, pady=5,
                           background=DARK_THEME["readonly_bg"],
                           foreground=DARK_THEME["text_fg"],
                           highlightthickness=0)
        text_widget.insert("1.0", text_content)
        text_widget.config(state=tk.DISABLED)
        text_widget.pack(fill=tk.X, expand=True, pady=(5, 0))

    def create_skipped_card_frame(self, parent, card_data):
        is_external_duplicate = card_data.get('duplicate_deck_name') and card_data['duplicate_deck_name'] != card_data['deck_name']
        style = "Duplicate.TFrame" if is_external_duplicate else "TFrame"

        card_frame = ttk.Frame(parent, padding=(5, 8), relief="groove", borderwidth=1, style=style)
        card_frame.pack(fill=tk.X, padx=5, pady=5, expand=True)

        front_text = f"Card: {card_data['front']}"
        if is_external_duplicate:
            front_text += f" (Duplicate in deck: '{card_data['duplicate_deck_name']}')"

        front_label = ttk.Label(card_frame, text=front_text, font=font.Font(family="Arial", size=10, weight="bold"),
                                background=DARK_THEME["duplicate_bg"] if is_external_duplicate else DARK_THEME["background"],
                                foreground=DARK_THEME["accent"])
        front_label.pack(anchor="w", pady=(0, 5))

        content_frame = ttk.Frame(card_frame)
        content_frame.pack(fill=tk.X, expand=True, pady=(0, 8))

        # Current Back
        ttk.Label(content_frame, text="Current Back in Anki / Reason:", font=self.label_font).grid(row=0, column=0, sticky='nw', pady=(0, 2))
        current_back_text = Text(content_frame, wrap=tk.WORD, height=3, width=35, font=self.text_font,
                                 relief="flat", bg=DARK_THEME["background"], fg=DARK_THEME["foreground"],
                                 highlightthickness=0)
        current_back_text.insert("1.0", card_data['back_old'])
        current_back_text.config(state=tk.DISABLED)
        current_back_text.grid(row=1, column=0, sticky='nsew', pady=(0, 10))

        # New Back
        ttk.Label(content_frame, text="New Back from Input:", font=self.label_font).grid(row=0, column=1, sticky='nw', padx=(15, 0), pady=(0, 2))
        new_back_text = Text(content_frame, wrap=tk.WORD, height=3, width=35, font=self.text_font,
                             relief="flat", bg=DARK_THEME["background"], fg=DARK_THEME["foreground"],
                             highlightthickness=0)
        new_back_text.insert("1.0", card_data['back_new'])
        new_back_text.config(state=tk.DISABLED)
        new_back_text.grid(row=1, column=1, sticky='nsew', padx=(15, 0), pady=(0, 10))

        content_frame.grid_columnconfigure(0, weight=1, minsize=200)
        content_frame.grid_columnconfigure(1, weight=1, minsize=200)

        if card_data.get('note_id'):
            action_frame = ttk.Frame(card_frame)
            action_frame.pack(fill=tk.X, pady=(5, 0))
            buttons = []

            def run_task_in_thread(target_func, *args):
                for btn in buttons:
                    if btn.winfo_exists(): btn.config(state=tk.DISABLED)

                def worker():
                    try:
                        target_func(*args)
                        self.action_queue.put({"type": "destroy_widget", "widget": card_frame})
                    except Exception:
                        logger.error("Exception in skipped card action thread", exc_info=True)
                        if card_frame.winfo_exists():
                            for btn_ in buttons:
                                if btn_.winfo_exists(): btn_.config(state=tk.NORMAL)

                threading.Thread(target=worker, daemon=True).start()

            def on_append():
                updated_back = f"{card_data['back_old']}<br><hr>{card_data['back_new']}"
                anki_utils.update_note_fields(card_data['note_id'], {"Back": updated_back})
                anki_utils.reset_cards([card_data['note_id']])

            def on_replace():
                anki_utils.update_note_fields(card_data['note_id'], {"Back": card_data['back_new']})
                anki_utils.reset_cards([card_data['note_id']])

            def on_reset():
                anki_utils.reset_cards([card_data['note_id']])

            def on_modify():
                anki_utils.open_editor_for_note(card_data['note_id'])
                anki_utils.reset_cards([card_data['note_id']])

            def on_force_add():
                note_to_add = {
                    "deckName": card_data['deck_name'],
                    "modelName": config.MODEL_NAME,
                    "fields": {"Front": card_data['front'], "Back": card_data['back_new']},
                    "tags": card_data['tags']
                }
                anki_utils.add_note_single(note_to_add)

            append_btn = ttk.Button(action_frame, text="Append & Reset", command=lambda: run_task_in_thread(on_append), style="ResultsWindow.TButton")
            replace_btn = ttk.Button(action_frame, text="Replace & Reset", command=lambda: run_task_in_thread(on_replace), style="ResultsWindow.TButton")
            reset_btn = ttk.Button(action_frame, text="Just Reset", command=lambda: run_task_in_thread(on_reset), style="ResultsWindow.TButton")
            modify_btn = ttk.Button(action_frame, text="Modify & Reset", command=lambda: run_task_in_thread(on_modify), style="ResultsWindow.TButton")
            force_add_btn = ttk.Button(action_frame, text="Force Add New", command=lambda: run_task_in_thread(on_force_add), style="ResultsWindow.TButton")

            buttons.extend([append_btn, replace_btn, reset_btn, modify_btn, force_add_btn])
            for btn in buttons:
                btn.pack(side=tk.LEFT, padx=(0, 8))


if __name__ == "__main__":
    logger_setup.setup_logging()

    try:
        if anki_utils.anki_request('version') is None:
            logger.info("Could not connect to AnkiConnect. Trying to launch Anki...")
            if anki_utils.launch_anki():
                if anki_utils.anki_request('version') is None:
                    logger.critical("Failed to connect to AnkiConnect after launching.")
                    messagebox.showerror("Anki Connection Error",
                                         "Anki was started, but could not connect.\nPlease check if the AnkiConnect add-on is installed and enabled.")
                else:
                    logger.info("Successfully connected to AnkiConnect after launching.")
                    root = tk.Tk()
                    app = AnkiImporterApp(root)
                    root.mainloop()
            else:
                messagebox.showerror("Anki Connection Error",
                                     "Could not connect to Anki and failed to launch it.\nPlease ensure Anki is installed and start it manually.")
        else:
            logger.info("Successfully connected to AnkiConnect.")
            root = tk.Tk()
            app = AnkiImporterApp(root)
            root.mainloop()
    except Exception as e:
        logger.critical("A fatal error occurred during application initialization.", exc_info=True)
        messagebox.showerror("Fatal Error",
                             f"A fatal error occurred: {e}\n\nPlease check the logs.txt file for details.")

    logger.info("Application shutting down.")
