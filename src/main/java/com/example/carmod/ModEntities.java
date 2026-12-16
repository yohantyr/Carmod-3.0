package com.example.carmod;

import com.example.carmod.entity.CarEntity;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.MobCategory;

public final class ModEntities {
	private static final Identifier CAR_ID = CarMod.id("car");

	/** One entity type for all cars; the variant is stored in the entity (see CarType). */
	public static final EntityType<CarEntity> CAR = Registry.register(
		BuiltInRegistries.ENTITY_TYPE,
		CAR_ID,
		EntityType.Builder.of(CarEntity::new, MobCategory.MISC)
			.sized(2.8f, 1.5f)
			.passengerAttachments(-0.1f)
			.clientTrackingRange(10)
			.updateInterval(1)
			.build(ResourceKey.create(Registries.ENTITY_TYPE, CAR_ID))
	);

	private ModEntities() {}

	public static void register() {
		// Touching the class runs the static initializer above.
	}
}
