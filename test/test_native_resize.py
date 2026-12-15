import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

try:
    import tkinter as tk
except ImportError:
    raise unittest.SkipTest("Tk is unavailable")


spec = importlib.util.spec_from_file_location("native_ui", Path(__file__).resolve().parents[1] / "native-ui.py")
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)


class ResizeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as error:
            raise unittest.SkipTest(str(error)) from error
        cls.root.withdraw()
        cls.addClassCleanup(cls.root.destroy)

    def test_gradient_reuses_bands_and_stays_at_viewport_origin(self):
        canvas = tk.Canvas(self.root)
        self.addCleanup(canvas.destroy)
        gradient = ui.CanvasGradient(canvas, ui.BG, ui.BG_END, diagonal=True)
        gradient.resize(800, 600)
        original = canvas.find_all()
        self.assertTrue(original)
        for width, height in ((630, 480), (1440, 900), (800, 600)):
            gradient.resize(width, height)
            self.assertEqual(canvas.find_all(), original)
            self.assertAlmostEqual(canvas.coords(original[0])[1], 0)
            self.assertAlmostEqual(max(canvas.coords(original[-1])[::2]), width + height)
        gradient.clear()
        self.assertFalse(canvas.find_all())
        gradient.resize(800, 600)
        self.assertAlmostEqual(canvas.coords("gradient")[1], 0)
        self.assertEqual(len(canvas.find_all()), len(original))

    def test_panel_keeps_layers_across_resize_and_hover(self):
        panel = ui.RoundedPanel(self.root, ui.PANEL, ui.LISTING_PANEL, ui.LINE)
        self.addCleanup(panel.destroy)
        layers = panel.backdrop.find_all()
        for width in (320, 480, 370):
            panel.resize_panel(SimpleNamespace(width=width, height=220))
            self.assertAlmostEqual(max(panel.backdrop.coords(layers[-1])[::2]), width - 1)
            panel.set_hovered(True)
            self.assertEqual(panel.backdrop.itemcget(layers[-1], "fill"), ui.DARK_CARD_HOVER)
            panel.set_hovered(False)
            self.assertEqual(panel.backdrop.itemcget(layers[-1], "fill"), ui.LISTING_PANEL)
            self.assertEqual(panel.backdrop.find_all(), layers)

    def test_moon_scene_resizes_and_reuses_images(self):
        canvas = tk.Canvas(self.root)
        self.addCleanup(canvas.destroy)
        scene = ui.MoonScene(canvas)
        scene.set_theme("light")
        self.assertIsNotNone(scene.avatar)
        images = set(canvas.tk.call("image", "names"))
        for width, height in ((967, 780), (1387, 800), (1160, 460)):
            reserved = scene.resize(width, height)
            self.assertGreater(reserved, 0)
            left, y, right, bottom = canvas.bbox(scene.art)
            self.assertGreater(left, width - reserved - 20 if width <= 1100 else 0)
            self.assertLess(right, width)
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(bottom, height)
            self.assertAlmostEqual(canvas.bbox("ridges")[3], height, delta=2)
        scene.set_theme("dark")
        self.assertEqual(canvas.itemcget(scene.moon, "fill"), ui.SKY_THEMES["dark"][3])
        self.assertEqual(scene.resize(607, 460), 0)
        self.assertIsNone(canvas.bbox(scene.art))
        scene.resize(967, 780)
        self.assertEqual(set(canvas.tk.call("image", "names")), images)
        self.assertAlmostEqual(canvas.bbox(scene.art)[1], (780 - scene.portrait.height()) // 2, delta=1)

    @patch.dict(ui.os.environ, {"STEAM_QUICK_SELL_DISABLE_UPDATE_CHECK": "1"})
    @patch.object(ui.SteamQuickSellApp, "run_async", lambda *args: None)
    @patch.object(ui.SteamQuickSellApp, "show_previous_update_result", lambda self: None)
    def test_scroll_moves_only_form_even_before_idle_redraw(self):
        window = tk.Toplevel(self.root)
        window.withdraw()
        window.overrideredirect(True)
        window.attributes("-alpha", 0)
        self.addCleanup(window.destroy)
        app = ui.SteamQuickSellApp(window)
        app.apply_status({"loggedIn": True, "account": "test"})
        app.preview_card.pack(fill="both", expand=True)
        app.delist_card.pack(fill="x")
        window.geometry("980x650+4800+3600")
        window.deiconify()
        window.update()

        scene, form = app.scene.canvas, app.canvas
        self.assertIsNot(scene, form)
        art = scene.bbox(app.scene.art)
        self.assertIsNotNone(art)
        self.assertGreater(art[0], form.winfo_x() + form.winfo_width())
        self.assertIn("SteamQuickSellPageWheel", scene.bindtags())
        with patch.object(window, "winfo_containing", return_value=scene):
            for delta in (-120, -240, 120, -120, 240):
                before = form.canvasy(0)
                app.on_mouse_wheel(SimpleNamespace(delta=delta, x_root=0, y_root=0))
                self.assertEqual(form.canvasy(0), before - delta // 120 * 52)
                self.assertEqual(scene.canvasy(0), 0)
                self.assertEqual(scene.bbox(app.scene.art), art)
            window.update()
        form.yview_moveto(1)
        window.update()
        self.assertGreater(form.canvasy(0), 0)
        self.assertEqual(form.canvasy(0) + form.winfo_height(), form.bbox(app.canvas_window)[3])
        self.assertEqual(scene.canvasy(0), 0)
        self.assertEqual(scene.bbox(app.scene.art), art)

        app.preview_card.pack_forget()
        app.delist_card.pack_forget()
        window.update()
        self.assertTrue(app.scroll_content.winfo_ismapped())
        self.assertEqual(form.canvasy(0) + form.winfo_height(), form.bbox(app.canvas_window)[3])
        self.assertEqual(scene.bbox(app.scene.art), art)

    def test_capped_width_and_grid_breakpoint_skip_redundant_layout(self):
        app = Mock(content_width=None, content_left=20)
        resize = ui.SteamQuickSellApp.resize_scroll_content
        resize(app, 1200)
        resize(app, 1300)
        app.canvas.itemconfigure.assert_called_once_with(app.canvas_window, width=ui.CONTENT_WIDTH)
        app.category_help.configure.assert_called_once()
        app.instant_mode.grid_configure.assert_not_called()
        resize(app, 640)
        resize(app, 660)
        app.instant_mode.grid_configure.assert_called_once()
        self.assertEqual(app.instant_mode.grid_configure.call_args.kwargs["row"], 1)
        resize(app, 800)
        self.assertEqual(app.instant_mode.grid_configure.call_count, 2)
        self.assertEqual(app.instant_mode.grid_configure.call_args.kwargs["row"], 0)


if __name__ == "__main__":
    unittest.main()
