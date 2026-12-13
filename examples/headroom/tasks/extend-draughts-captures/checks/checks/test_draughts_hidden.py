import unittest

from draughts import (BLACK, WHITE, AmbiguousMoveError, Board, Game, GameOverError,
                      IllegalMoveError, Move, NotationError, Piece, apply_move, format_game,
                      legal_moves, parse_fen, parse_game, to_rc)


def moves(fen):
    return [str(m) for m in Game.from_fen(fen).legal_moves()]


REPEAT = ["32-28", "1-5", "28-32", "5-1"]
KINGS_20 = ["32-28", "1-5", "28-32", "5-1", "32-5", "1-15", "5-27", "15-22", "27-31", "22-15",
            "31-26", "15-11", "26-23", "11-8", "23-30", "8-11", "30-21", "11-8", "21-3", "8-18"]
AFTER_MAN = ["1-19", "32-5", "19-6", "5-27", "6-10", "27-14", "10-28", "14-3", "28-32", "3-12",
             "32-18", "12-19", "18-27", "19-30", "27-32", "30-16", "32-28", "16-2", "28-19",
             "2-6"]


class ExistingBehaviour(unittest.TestCase):
    def test_numbering_and_opening(self):
        self.assertEqual(to_rc(1), (0, 1))
        self.assertEqual(to_rc(32), (7, 6))
        self.assertEqual(moves("W:W21,22,23,24,25,26,27,28,29,30,31,32:B1,2,3,4,5,6,7,8,9,10,11,12"),
                         ["21-17", "22-17", "22-18", "23-18", "23-19", "24-19", "24-20"])
        self.assertEqual([str(m) for m in Game().legal_moves()][:2], ["21-17", "22-17"])

    def test_play_undo_illegal(self):
        g = Game()
        g.play("22-18")
        g.play("11-15")
        self.assertEqual(format_game(g), "1. 22-18 11-15")
        before = g.fen()
        with self.assertRaises(IllegalMoveError):
            g.play("24-19")
        self.assertEqual(g.fen(), before)
        with self.assertRaises(NotationError):
            g.play("22=18")
        g.undo()
        self.assertEqual(g.turn, BLACK)
        self.assertEqual(g.board.get(11), Piece(BLACK, False))
        g.undo()
        self.assertEqual(g.fen(), Game().fen())
        with self.assertRaises(IllegalMoveError):
            g.undo()

    def test_simple_promotion_and_win(self):
        g = Game.from_fen("W:W6:B")
        g.play("6-1")
        self.assertEqual(g.fen(), "B:WK1:B")
        self.assertEqual(g.result, WHITE)
        self.assertIsNone(g.draw_reason)
        self.assertEqual(g.legal_moves(), [])
        with self.assertRaises(GameOverError):
            g.play("1-5")
        g.undo()
        self.assertIsNone(g.result)

    def test_records(self):
        g = parse_game("1. 22-18 12-16 2. 24-20")
        self.assertEqual(format_game(g), "1. 22-18 12-16 2. 24-20")
        g = Game.from_fen("B:W30:B5")
        g.play("5-9")
        g.play("30-26")
        self.assertEqual(format_game(g, start_turn=BLACK), "1... 5-9 2. 30-26")


class FlyingKings(unittest.TestCase):
    def test_king_slides(self):
        self.assertEqual(moves("W:WK18,11:B32"), [
            "11-7", "11-8", "18-5", "18-9", "18-14", "18-15", "18-22", "18-23", "18-25",
            "18-27", "18-29"])

    def test_men_still_step(self):
        self.assertEqual(moves("W:W18:B1"), ["18-14", "18-15"])
        self.assertEqual(moves("B:W32:B14"), ["14-17", "14-18"])

    def test_king_long_move_play(self):
        g = Game.from_fen("W:WK29:B4")
        g.play("29-11")
        self.assertEqual(g.board.get(11), Piece(WHITE, True))


class Captures(unittest.TestCase):
    def test_man_captures_backwards(self):
        self.assertEqual(moves("W:W18,30:B22"), ["18x25"])
        self.assertEqual(moves("B:W14:B18"), ["18x9"])

    def test_mandatory(self):
        self.assertEqual(moves("W:W22,30:B18"), ["22x15"])
        g = Game.from_fen("W:W22,30:B18")
        for text in ["30-26", "30-25"]:
            with self.assertRaises(IllegalMoveError):
                g.play(text)

    def test_ties_all_legal(self):
        g = Game.from_fen("W:W22:B18,10,11")
        got = g.legal_moves()
        self.assertEqual([str(m) for m in got], ["22x15x6", "22x15x8"])
        self.assertEqual(got[0], Move((22, 15, 6), (18, 10)))
        self.assertEqual(got[1].captures, (18, 11))

    def test_maximum_capture_is_global(self):
        self.assertEqual(moves("W:W22,28:B10,18,24"), ["22x15x6"])
        self.assertEqual(moves("W:W22,28:B10,18,K24"), ["22x15x6"])

    def test_loop_returns_to_start(self):
        g = Game.from_fen("W:W22:B9,10,17,18")
        got = g.legal_moves()
        self.assertEqual([str(m) for m in got], ["22x13x6x15x22", "22x15x6x13x22"])
        self.assertEqual(got[0].captures, (17, 9, 10, 18))
        self.assertEqual(got[1].captures, (18, 10, 9, 17))
        g.play("22x15x6x13x22")
        self.assertEqual(g.fen(), "B:W22:B")
        self.assertEqual(g.result, WHITE)

    def test_flying_king_captures(self):
        self.assertEqual(moves("W:WK29:B22"), ["29x4", "29x8", "29x11", "29x15", "29x18"])
        self.assertEqual(moves("W:WK29:B25,18,11"), ["29x22x15x4", "29x22x15x8"])

    def test_captured_pieces_block(self):
        g = Game.from_fen("W:WK29:B22,10,9,26")
        got = g.legal_moves()
        self.assertEqual([str(m) for m in got], ["29x15x6x13"])
        self.assertEqual(got[0].captures, (22, 10, 9))
        g.play("29x15x6x13")
        self.assertEqual(g.fen(), "B:WK13:B26")

    def test_no_jump_over_two_or_own(self):
        g = Game.from_fen("W:WK29:B25,22")
        self.assertEqual(g.legal_moves(), [])
        self.assertEqual(g.result, BLACK)
        self.assertEqual(moves("W:WK29,22:B18"), ["22x15"])

    def test_module_level_functions(self):
        board, turn = parse_fen("W:W22:B18,10,11")
        got = legal_moves(board, turn)
        self.assertEqual([str(m) for m in got], ["22x15x6", "22x15x8"])
        after = apply_move(board, got[0])
        self.assertEqual(board.get(18), Piece(BLACK))
        self.assertIsNone(after.get(18))
        self.assertIsNone(after.get(10))
        self.assertEqual(after.get(11), Piece(BLACK))
        self.assertEqual(after.get(6), Piece(WHITE))


class Promotion(unittest.TestCase):
    def test_ends_on_far_row(self):
        g = Game.from_fen("W:W9:B6,7,8")
        self.assertEqual([str(m) for m in g.legal_moves()], ["9x2x11x4"])
        g.play("9x2x11x4")
        self.assertEqual(g.board.get(4), Piece(WHITE, True))
        g = Game.from_fen("B:W27:B23")
        self.assertEqual([str(m) for m in g.legal_moves()], ["23x32"])
        g.play("23x32")
        self.assertEqual(g.board.get(32), Piece(BLACK, True))
        self.assertEqual(g.result, BLACK)

    def test_passing_far_row_continues_as_man(self):
        g = Game.from_fen("W:W10:B7,8,23")
        self.assertEqual([str(m) for m in g.legal_moves()], ["10x3x12"])
        g.play("10x3x12")
        self.assertEqual(g.board.get(12), Piece(WHITE, False))
        self.assertEqual(g.board.get(23), Piece(BLACK, False))


class Notation(unittest.TestCase):
    def test_full_and_short(self):
        g = Game.from_fen("W:W22:B18,10,11")
        self.assertEqual(g.find_move("  22x15x6 ").path, (22, 15, 6))
        self.assertEqual(g.find_move("22x8").path, (22, 15, 8))
        with self.assertRaises(IllegalMoveError):
            g.find_move("22x15")
        with self.assertRaises(IllegalMoveError):
            g.find_move("22x15x7")
        with self.assertRaises(IllegalMoveError):
            g.find_move("22-15")
        k = Game.from_fen("W:WK29:B22")
        self.assertEqual(k.find_move("29x15").path, (29, 15))
        with self.assertRaises(IllegalMoveError):
            k.find_move("29-25")

    def test_ambiguous(self):
        g = Game.from_fen("W:W22:B9,10,17,18")
        with self.assertRaises(AmbiguousMoveError):
            g.find_move("22x22")
        self.assertTrue(issubclass(AmbiguousMoveError, IllegalMoveError))
        g.play("22x13x6x15x22")
        self.assertEqual(g.history[-1].captures, (17, 9, 10, 18))

    def test_malformed(self):
        g = Game.from_fen("W:W22:B18,10,11")
        for text in ["22 x 15x6", "22x", "x22x15", "22-15x6", "22X15X6", "22x33", "22x0",
                     "22xx15", "22", "", "22x15-6", "a-b", "22-18-14"]:
            with self.subTest(text=text):
                with self.assertRaises(NotationError):
                    g.find_move(text)

    def test_str(self):
        self.assertEqual(str(Move((22, 15, 6), (18, 10))), "22x15x6")
        self.assertEqual(str(Move((29, 4), (22,))), "29x4")
        self.assertEqual(str(Move((22, 18))), "22-18")

    def test_record_round_trip(self):
        text = "1. 22-18 11-15 2. 18x11 8x15"
        g = parse_game(text)
        self.assertEqual(format_game(g), text)
        self.assertEqual([m.captures for m in g.history], [(), (), (15,), (11,)])
        g2 = parse_game("1. 22-18 11-15 2. 18x11 7x16")
        self.assertEqual(g2.board.get(16), Piece(BLACK))
        self.assertIsNone(g2.board.get(11))
        g3 = parse_game("1. 9x2x11x4", fen="W:W9:B6,7,8,32")
        self.assertEqual(format_game(g3), "1. 9x2x11x4")


class Draws(unittest.TestCase):
    def test_repetition(self):
        g = Game.from_fen("W:WK32:BK1")
        for text in REPEAT + REPEAT[:3]:
            g.play(text)
            self.assertIsNone(g.result)
        g.play(REPEAT[3])
        self.assertEqual((g.result, g.draw_reason), ("draw", "repetition"))
        self.assertEqual(g.legal_moves(), [])
        with self.assertRaises(GameOverError):
            g.play("32-28")

    def test_repetition_undo(self):
        g = Game.from_fen("W:WK32:BK1")
        for text in REPEAT + REPEAT:
            g.play(text)
        g.undo()
        self.assertEqual((g.result, g.draw_reason), (None, None))
        g.play(REPEAT[3])
        self.assertEqual(g.draw_reason, "repetition")
        for _ in range(8):
            g.undo()
        for text in REPEAT:
            g.play(text)
        self.assertIsNone(g.result)
        for text in REPEAT[:3]:
            g.play(text)
            self.assertIsNone(g.result)

    def test_king_moves(self):
        g = Game.from_fen("W:WK32:BK1")
        for i, text in enumerate(KINGS_20):
            self.assertIsNone(g.result, i)
            g.play(text)
        self.assertEqual((g.result, g.draw_reason), ("draw", "kings"))
        g.undo()
        self.assertIsNone(g.result)
        g.undo()
        g.play(KINGS_20[18])
        self.assertIsNone(g.result)
        g.play(KINGS_20[19])
        self.assertEqual(g.draw_reason, "kings")

    def test_man_move_resets(self):
        g = Game.from_fen("W:WK32,21:BK1")
        g.play("21-17")
        for text in AFTER_MAN[:19]:
            g.play(text)
            self.assertIsNone(g.result)
        g.play(AFTER_MAN[19])
        self.assertEqual((g.result, g.draw_reason), ("draw", "kings"))

    def test_counts_only_this_game(self):
        g = Game.from_fen("W:WK32:BK1")
        for text in KINGS_20[:10]:
            g.play(text)
        g2 = Game.from_fen(g.fen())
        for text in KINGS_20[10:]:
            g2.play(text)
        self.assertIsNone(g2.result)


if __name__ == "__main__":
    unittest.main()
