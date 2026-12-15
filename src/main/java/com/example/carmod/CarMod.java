package com.example.carmod;

import com.example.carmod.entity.CarEntity;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.event.player.UseEntityCallback;
import net.minecraft.resources.Identifier;
import net.minecraft.world.InteractionResult;

public class CarMod implements ModInitializer {
	public static final String MOD_ID = "carmod";

	public static Identifier id(String path) {
		return Identifier.fromNamespaceAndPath(MOD_ID, path);
	}

	@Override
	public void onInitialize() {
		ModEntities.register();
		ModItems.register();

		// Right-click a car to get in.
		UseEntityCallback.EVENT.register((player, level, hand, entity, hitResult) -> {
			if (entity instanceof CarEntity car && !player.isSpectator() && !player.isSecondaryUseActive()) {
				if (!level.isClientSide() && car.getPassengers().isEmpty()) {
					player.startRiding(car);
				}
				return InteractionResult.SUCCESS;
			}
			return InteractionResult.PASS;
		});
	}
}
