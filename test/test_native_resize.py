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
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            raise unittest.SkipTest(str(error)) from error
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    @staticmethod
    def close_window(window):
        for timer in window.tk.call("after", "info"):
            window.after_cancel(timer)
        window.destroy()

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
        self.addCleanup(self.close_window, window)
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

    @unittest.skipUnless(ui.os.name == "nt", "Windows taskbar restore")
    @patch.dict(ui.os.environ, {"STEAM_QUICK_SELL_DISABLE_UPDATE_CHECK": "1"})
    @patch.object(ui.SteamQuickSellApp, "show_previous_update_result", lambda self: None)
    @patch.object(ui.SteamQuickSellApp, "run_async", lambda *args: None)
    def test_minimize_restore_preserves_frame_and_handles_content_shrink(self):
        window = tk.Toplevel(self.root)
        window.withdraw()
        self.addCleanup(self.close_window, window)
        app = ui.SteamQuickSellApp(window)
        app.apply_status({"loggedIn": True, "account": "test"})
        app.preview_card.pack(fill="both", expand=True)
        app.delist_card.pack(fill="x")
        app.price_var.set("4.56")
        window.geometry("980x650+4800+3600")
        window.update_idletasks()
        children = window.winfo_children()
        ui.show_main_window(window)
        window.update()
        buffer = window._restore_buffer
        self.assertEqual(window.attributes("-alpha"), 1.0)
        self.assertIsNone(buffer.size)

        for theme in ("light", "dark"):
            app.apply_theme(theme)
            app.canvas.yview_moveto(1)
            window.update()
            offset = app.canvas.canvasy(0)
            self.assertGreater(offset, 0)
            art = app.scene_canvas.bbox(app.scene.art)
            self.assertIsNotNone(art)
            with patch.object(app, "update_scroll_region", wraps=app.update_scroll_region) as layout, \
                    patch.object(app.scene, "resize", wraps=app.scene.resize) as resize:
                for _ in range(2):
                    window.iconify()
                    window.update()
                    self.assertEqual(buffer.size, (980, 650))
                    window.deiconify()
                    window.update()
                    self.assertIsNone(buffer.dc)
                    self.assertIsNone(buffer.bitmap)
                    self.assertEqual(window.winfo_children(), children)
                    self.assertEqual(app.price_var.get(), "4.56")
                    self.assertEqual(app.canvas.canvasy(0), offset)
                    self.assertEqual(app.scene_canvas.bbox(app.scene.art), art)
                    self.assertTrue(app.scroll_content.winfo_ismapped())
                layout.assert_not_called()
                resize.assert_not_called()

        window.iconify()
        window.update()
        app.preview_card.pack_forget()
        app.delist_card.pack_forget()
        window.update()
        window.deiconify()
        window.update()
        self.assertTrue(app.scroll_content.winfo_ismapped())
        self.assertEqual(app.canvas.canvasy(0) + app.canvas.winfo_height(), app.scroll_region[3])
        self.assertLess(app.canvas.canvasy(0), offset)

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

    @patch.dict(ui.os.environ, {"STEAM_QUICK_SELL_DISABLE_UPDATE_CHECK": "1"})
    @patch.object(ui.SteamQuickSellApp, "show_previous_update_result", lambda self: None)
    @patch.object(ui.SteamQuickSellApp, "run_async")
    def test_custom_reference_follows_selection_without_changing_sale(self, async_call):
        window = tk.Toplevel(self.root)
        window.withdraw()
        window.overrideredirect(True)
        window.attributes("-alpha", 0)
        self.addCleanup(self.close_window, window)
        app = ui.SteamQuickSellApp(window)
        app.apply_status({"loggedIn": True, "account": "test"})
        window.geometry("620x460+4800+3600")
        window.deiconify()
        window.update()
        data = {
            "previewId": "test", "totalFound": 3, "usableCount": 3,
            "serverTime": 1000, "expiresAt": 601000,
            "groups": [{"name": "普通卡", "count": 2}, {"name": "闪亮卡", "count": 1}],
        }
        app.price_var.set("1.23")
        async_call.reset_mock()
        app.render_preview(data)
        window.update()
        self.assertTrue(app.reference_panel.winfo_ismapped())
        self.assertEqual(app.reference_index, 0)
        self.assertNotIn("market_price", app.items_tree["displaycolumns"])
        self.assertLessEqual(sum(app.items_tree.column(key, "width") for key in ("name", "game", "count")),
                             app.items_tree.winfo_width())

        def get_request():
            # A slow Tk repaint may already have fired the debounced request.
            if app.reference_after is not None:
                callback = window.tk.call("after", "info", app.reference_after)[0]
                window.tk.call("after", "cancel", app.reference_after)
                window.tk.call(callback)
            async_call.assert_called_once()
            request = async_call.call_args.args
            async_call.reset_mock()
            return request

        _, old_result, _ = get_request()
        app.items_tree.selection_set(app.items_tree.get_children()[1])
        window.update()
        work, new_result, _ = get_request()
        with patch.object(app, "api") as api:
            work()
            self.assertEqual(api.call_args.args[2]["groupIndex"], 1)
        new_result({"lowest": "¥3.80", "highest": "暂无求购", "asOf": 2000})
        old_result({"lowest": "¥0.50", "highest": "¥0.20", "asOf": 1500})
        self.assertEqual(app.reference_lowest.cget("text"), "¥3.80")
        self.assertEqual(app.reference_highest.cget("text"), "暂无求购")
        self.assertIn("闪亮卡", app.reference_detail.cget("text"))
        app.reference_refresh.invoke()
        work, _, failed = get_request()
        with patch.object(app, "api") as api:
            work()
            self.assertTrue(api.call_args.args[2]["refresh"])
        failed(TimeoutError())
        self.assertEqual(app.reference_lowest.cget("text"), "读取失败")
        self.assertEqual(app.price_var.get(), "1.23")
        self.assertEqual(app.sale_quantity(), 3)
        for mode in ("lowest", "highest_buy"):
            app.render_preview({**data, "marketPriceMode": mode})
            window.update()
            self.assertFalse(app.reference_panel.winfo_ismapped())
            self.assertIsNone(app.reference_after)


if __name__ == "__main__":
    unittest.main()
