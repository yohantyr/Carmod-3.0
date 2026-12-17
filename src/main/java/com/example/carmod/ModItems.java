package com.example.carmod;

import java.util.EnumMap;
import java.util.Map;
import net.fabricmc.fabric.api.itemgroup.v1.ItemGroupEvents;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.item.CreativeModeTabs;
import net.minecraft.world.item.Item;

public final class ModItems {
	public static final Map<CarType, Item> CAR_ITEMS = new EnumMap<>(CarType.class);
    public static final Item GAS_CAN = registerSimple("gas_can");
    public static final Item NITRO_CAN = registerSimple("nitro_can");
    private static Item registerSimple(String name) { ResourceKey<Item> key = ResourceKey.create(Registries.ITEM, CarMod.id(name)); return Registry.register(BuiltInRegistries.ITEM, key, new Item(new Item.Properties().setId(key))); }

	private ModItems() {}

	public static void register() {
		for (CarType type : CarType.values()) {
			Identifier id = CarMod.id(type.id);
			ResourceKey<Item> key = ResourceKey.create(Registries.ITEM, id);
			Item item = new CarItem(type, new Item.Properties().setId(key).stacksTo(1));
			Registry.register(BuiltInRegistries.ITEM, key, item);
			CAR_ITEMS.put(type, item);
		}

		ItemGroupEvents.modifyEntriesEvent(CreativeModeTabs.TOOLS_AND_UTILITIES)
			.register(entries -> CAR_ITEMS.values().forEach(item -> entries.accept(item)));
	}
}
