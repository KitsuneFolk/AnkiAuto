import unittest
from unittest.mock import patch

import anki_utils
import config


class TestGetInfoForExistingNotes(unittest.TestCase):
    """Tests for the get_info_for_existing_notes function."""

    @patch('anki_utils.anki_request')
    def test_query_excludes_ignored_deck_and_is_correctly_formatted(self, mock_anki_request):
        """
        Verify that the query sent to AnkiConnect excludes the ignored deck
        and is formatted correctly for multiple notes.
        """
        # Mock the response from anki_request to prevent actual network calls
        mock_anki_request.side_effect = [
            {"result": [], "error": None},  # Mock response for findNotes
            {"result": [], "error": None}   # Mock response for notesInfo
        ]

        deck_name = "any-deck"  # This should be ignored by the function's query logic
        front_texts = ["front1", 'front2 with "quotes"']

        anki_utils.get_info_for_existing_notes(deck_name, front_texts)

        # Check that anki_request was called for 'findNotes'
        self.assertGreaterEqual(mock_anki_request.call_count, 1, "anki_request was not called")
        first_call_args = mock_anki_request.call_args_list[0]
        action_arg = first_call_args[0][0]
        params_arg = first_call_args[1]
        self.assertEqual(action_arg, "findNotes", "The action should be findNotes")

        # The query should not contain the target deck name, but should exclude the ignored deck
        actual_query = params_arg.get("query")
        self.assertNotIn(deck_name, actual_query, "Query should not be specific to the target deck")

        # Check if the query is formatted as expected, including the deck exclusion
        expected_fronts = '("Front:front1" or "Front:front2 with \\\"quotes\\\"")'
        expected_query = f'{expected_fronts} -deck:"{config.IGNORED_DECK_NAME}"'
        self.assertEqual(actual_query, expected_query, "Query format is incorrect")

    @patch('anki_utils.anki_request')
    def test_deck_name_is_added_to_note_info(self, mock_anki_request):
        """
        Verify that the deck name is correctly fetched and added to the note info.
        """
        # Mock responses for the sequence of AnkiConnect calls
        mock_anki_request.side_effect = [
            # 1. findNotes
            {"result": [101, 102], "error": None},
            # 2. notesInfo
            {"result": [
                {"noteId": 101, "fields": {"Front": {"value": "front1"}}, "cards": [201]},
                {"noteId": 102, "fields": {"Front": {"value": "front2"}}, "cards": [202]}
            ], "error": None},
            # 3. cardsInfo
            {"result": [
                {"cardId": 201, "deckName": "Deck A"},
                {"cardId": 202, "deckName": "Deck B"}
            ], "error": None}
        ]

        deck_name = "ImportDeck"
        front_texts = ["front1", "front2"]

        result_map = anki_utils.get_info_for_existing_notes(deck_name, front_texts)

        # Check that the deck names were added to the note info objects
        self.assertIn("deckName", result_map["front1"])
        self.assertEqual(result_map["front1"]["deckName"], "Deck A")
        self.assertIn("deckName", result_map["front2"])
        self.assertEqual(result_map["front2"]["deckName"], "Deck B")

        # Verify that anki_request was called three times with the correct actions
        self.assertEqual(mock_anki_request.call_count, 3)
        self.assertEqual(mock_anki_request.call_args_list[0][0][0], "findNotes")
        self.assertEqual(mock_anki_request.call_args_list[1][0][0], "notesInfo")
        self.assertEqual(mock_anki_request.call_args_list[2][0][0], "cardsInfo")


if __name__ == '__main__':
    unittest.main(verbosity=2)
