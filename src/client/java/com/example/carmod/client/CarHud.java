package com.example.carmod.client;

import com.example.carmod.entity.CarEntity;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphics;

/** Speedometer, gas gauge and nitro bar. Only shown while you are sitting in a car. */
public final class CarHud {
	private static final int WHITE = 0xFFFFFFFF;
	private static final int ORANGE = 0xFFE17814;

	private CarHud() {}

	public static void render(GuiGraphics g, DeltaTracker delta) {
		Minecraft mc = Minecraft.getInstance();
		if (mc.player == null || mc.options.hideGui) {
			return;
		}
		if (!(mc.player.getVehicle() instanceof CarEntity car)) {
			return;
		}
		Font font = mc.font;
		boolean creative = mc.player.getAbilities().instabuild;

		int pw = 136;
		int ph = 64;
		int x = g.guiWidth() - pw - 8;
		int y = g.guiHeight() - ph - 36;

		// panel + orange frame
		g.fill(x, y, x + pw, y + ph, 0xB8101014);
		g.fill(x - 1, y - 1, x + pw + 1, y, ORANGE);
		g.fill(x - 1, y + ph, x + pw + 1, y + ph + 1, ORANGE);
		g.fill(x - 1, y, x, y + ph, ORANGE);
		g.fill(x + pw, y, x + pw + 1, y + ph, ORANGE);

		// speed (blocks per tick x 20 ticks x 3.6 = km/h)
		int kmh = Math.round(Math.abs(car.getSpeed()) * 72.0f);
		g.drawString(font, kmh + " km/h", x + 6, y + 5, WHITE, true);

		// gas gauge
		float frac = creative ? 1.0f : (float) car.getFuel() / CarEntity.FUEL_MAX;
		boolean blink = (System.currentTimeMillis() / 300) % 2 == 0;
		String pct = creative ? "CREATIVE" : (int) (frac * 100) + "%";
		int gasColor = frac > 0.4f ? 0xFF3CD04A : frac > 0.15f ? 0xFFF0C419 : 0xFFE03030;
		g.drawString(font, "GAS", x + 6, y + 20, WHITE, true);
		g.drawString(font, pct, x + pw - 6 - font.width(pct), y + 20, gasColor, true);
		int bx = x + 6;
		int bw = pw - 12;
		g.fill(bx, y + 31, bx + bw, y + 39, 0xFF2A2A2E);
		g.fill(bx, y + 31, bx + Math.round(bw * frac), y + 39, gasColor);
		if (!creative && car.getFuel() <= 0 && blink) {
			g.drawString(font, "OUT OF GAS!", x + 6, y + 5 + 0, 0xFFFF4040, true);
		}

		// nitro bar (or a hint when idle)
		int nitro = car.getNitro();
		if (nitro > 0) {
			g.drawString(font, "NITRO", x + 6, y + 43, 0xFF40B0FF, true);
			g.fill(bx, y + 54, bx + bw, y + 59, 0xFF2A2A2E);
			g.fill(bx, y + 54, bx + Math.round(bw * nitro / (float) CarEntity.NITRO_MAX), y + 59, 0xFF40B0FF);
		} else {
			g.drawString(font, "[Jump] horn", x + 6, y + 47, 0xFF8A8A92, false);
		}
	}
}
