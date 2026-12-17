package com.example.carmod;

import com.example.carmod.entity.CarEntity;
import java.util.Map;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.event.player.UseEntityCallback;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;

public class CarMod implements ModInitializer {
	public static final String MOD_ID = "carmod";

	/** Colour names in paint-index order (index 0 is the factory graphite, 1-16 are the dyes). */
	public static final String[] COLOR_NAMES = {
		"graphite", "white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray",
		"light_gray", "cyan", "purple", "blue", "brown", "green", "red", "black"
	};

	/** Right-click a car with a dye to repaint it; a sponge washes it back to graphite. */
	private static final Map<Item, Integer> PAINT = Map.ofEntries(
		Map.entry(Items.SPONGE, 0),
		Map.entry(Items.WHITE_DYE, 1), Map.entry(Items.ORANGE_DYE, 2), Map.entry(Items.MAGENTA_DYE, 3),
		Map.entry(Items.LIGHT_BLUE_DYE, 4), Map.entry(Items.YELLOW_DYE, 5), Map.entry(Items.LIME_DYE, 6),
		Map.entry(Items.PINK_DYE, 7), Map.entry(Items.GRAY_DYE, 8), Map.entry(Items.LIGHT_GRAY_DYE, 9),
		Map.entry(Items.CYAN_DYE, 10), Map.entry(Items.PURPLE_DYE, 11), Map.entry(Items.BLUE_DYE, 12),
		Map.entry(Items.BROWN_DYE, 13), Map.entry(Items.GREEN_DYE, 14), Map.entry(Items.RED_DYE, 15),
		Map.entry(Items.BLACK_DYE, 16)
	);

	public static Identifier id(String path) {
		return Identifier.fromNamespaceAndPath(MOD_ID, path);
	}

	/** Fuel units one item is worth (0 = not a fuel). A full tank is CarEntity.FUEL_MAX = 9000. */
	private static int fuelValue(ItemStack stack) {
		if (stack.is(ModItems.GAS_CAN)) return 3600;
		if (stack.is(Items.LAVA_BUCKET)) return 4500;
		if (stack.is(Items.COAL_BLOCK)) return 3600;
		if (stack.is(Items.BLAZE_ROD)) return 1200;
		if (stack.is(Items.COAL) || stack.is(Items.CHARCOAL)) return 400;
		return 0;
	}

	@Override
	public void onInitialize() {
		ModEntities.register();
		ModItems.register();
		ModSounds.register();

		UseEntityCallback.EVENT.register((player, level, hand, entity, hitResult) -> {
			if (!(entity instanceof CarEntity car) || player.isSpectator()) {
				return InteractionResult.PASS;
			}
			ItemStack held = player.getItemInHand(hand);
			boolean creative = player.getAbilities().instabuild;
			boolean server = !level.isClientSide();

			// ---- refuel: gas can, coal, charcoal, blaze rod, lava bucket ...
			int fuel = fuelValue(held);
			if (fuel > 0) {
				if (server) {
					if (car.getFuel() >= CarEntity.FUEL_MAX - 20) {
						player.displayClientMessage(Component.literal("Tank is full"), true);
					} else {
						car.addFuel(fuel);
						level.playSound(null, car.blockPosition(), SoundEvents.BUCKET_EMPTY, SoundSource.PLAYERS, 1.0f, 1.0f);
						if (!creative) {
							if (held.is(Items.LAVA_BUCKET)) {
								player.setItemInHand(hand, new ItemStack(Items.BUCKET));
							} else {
								held.shrink(1);
							}
						}
						player.displayClientMessage(Component.literal("Fuel: " + (car.getFuel() * 100 / CarEntity.FUEL_MAX) + "%"), true);
					}
				}
				return InteractionResult.SUCCESS;
			}

			// ---- nitro: 15 seconds of extra power (and double fuel use)
			if (held.is(ModItems.NITRO_CAN)) {
				if (server) {
					if (car.getNitro() > 300) {
						player.displayClientMessage(Component.literal("Nitro already active"), true);
					} else {
						car.addNitro(300);
						level.playSound(null, car.blockPosition(), SoundEvents.FIRECHARGE_USE, SoundSource.PLAYERS, 1.0f, 1.0f);
						if (!creative) {
							held.shrink(1);
						}
						player.displayClientMessage(Component.literal("NITRO!"), true);
					}
				}
				return InteractionResult.SUCCESS;
			}

			// ---- paint: any dye, or a sponge to wash it off
			Integer paint = PAINT.get(held.getItem());
			if (paint != null) {
				if (server && car.getColorIndex() != paint) {
					car.setColorIndex(paint);
					level.playSound(null, car.blockPosition(), SoundEvents.DYE_USE, SoundSource.PLAYERS, 1.0f, 1.0f);
					if (!creative && paint != 0) {
						held.shrink(1);
					}
					player.displayClientMessage(Component.literal("Painted " + COLOR_NAMES[paint].replace('_', ' ')), true);
				}
				return InteractionResult.SUCCESS;
			}

			// ---- otherwise: get in
			if (!player.isSecondaryUseActive()) {
				if (server && car.getPassengers().isEmpty()) {
					player.startRiding(car);
				}
				return InteractionResult.SUCCESS;
			}
			return InteractionResult.PASS;
		});
	}
}
