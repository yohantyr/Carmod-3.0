package com.example.carmod;

import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.sounds.SoundEvent;

public final class ModSounds {
	/** The car horn (assets/carmod/sounds/horn.ogg, declared in sounds.json). */
	public static final SoundEvent HORN = register("horn");

	private ModSounds() {}

	private static SoundEvent register(String name) {
		Identifier id = CarMod.id(name);
		return Registry.register(BuiltInRegistries.SOUND_EVENT, id, SoundEvent.createVariableRangeEvent(id));
	}

	public static void register() {
		// Touching the class runs the static initializer above.
	}
}
