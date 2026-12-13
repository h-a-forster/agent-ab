import unittest

from draughts import (BLACK, WHITE, Game, GameOverError, IllegalMoveError, NotationError,
                      format_game, parse_game, to_rc)


class Geometry(unittest.TestCase):
    def test_numbering(self):
        self.assertEqual(to_rc(1), (0, 1))
        self.assertEqual(to_rc(5), (1, 0))
        self.assertEqual(to_rc(32), (7, 6))


class Opening(unittest.TestCase):
    def test_initial_moves(self):
        g = Game()
        self.assertEqual([str(m) for m in g.legal_moves()],
                         ["21-17", "22-17", "22-18", "23-18", "23-19", "24-19", "24-20"])

    def test_play_and_undo(self):
        g = Game()
        g.play("22-18")
        self.assertEqual(g.turn, BLACK)
        g.play("11-15")
        self.assertEqual(format_game(g), "1. 22-18 11-15")
        g.undo()
        self.assertEqual(g.turn, BLACK)
        self.assertEqual(g.board.get(11).color, BLACK)

    def test_illegal(self):
        g = Game()
        with self.assertRaises(IllegalMoveError):
            g.play("22-15")
        with self.assertRaises(NotationError):
            g.play("22=18")


class Endings(unittest.TestCase):
    def test_promotion_and_win(self):
        g = Game.from_fen("W:W6:B")
        self.assertIsNone(g.result)
        g.play("6-1")
        self.assertTrue(g.board.get(1).king)
        self.assertEqual(g.fen(), "B:WK1:B")
        self.assertEqual(g.result, WHITE)
        self.assertEqual(g.legal_moves(), [])
        with self.assertRaises(GameOverError):
            g.play("1-5")
        g.undo()
        self.assertIsNone(g.result)
        g = Game.from_fen("W:W6:B28")
        g.play("6-2")
        g.play("28-32")
        self.assertEqual(g.fen(), "W:WK2:BK32")

    def test_record_round_trip(self):
        g = parse_game("1. 22-18 12-16 2. 24-20")
        self.assertEqual(format_game(g), "1. 22-18 12-16 2. 24-20")
