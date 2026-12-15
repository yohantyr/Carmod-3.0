package com.example.carmod;

import com.example.carmod.entity.CarEntity;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.level.Level;

/** Right-click a block with this item to place the matching car. */
public class CarItem extends Item {
	private final CarType type;

	public CarItem(CarType type, Properties properties) {
		super(properties);
		this.type = type;
	}

	public CarType getCarType() {
		return type;
	}

	@Override
	public InteractionResult useOn(UseOnContext context) {
		Level level = context.getLevel();
		if (!(level instanceof ServerLevel)) {
			return InteractionResult.SUCCESS;
		}

		BlockPos pos = context.getClickedPos().relative(context.getClickedFace());
		CarEntity car = new CarEntity(ModEntities.CAR, level);
		car.setCarType(type);
		car.setPos(pos.getX() + 0.5, pos.getY(), pos.getZ() + 0.5);
		car.setYRot(context.getRotation());
		level.addFreshEntity(car);

		Player player = context.getPlayer();
		if (player == null || !player.getAbilities().instabuild) {
			context.getItemInHand().shrink(1);
		}
		return InteractionResult.SUCCESS;
	}
}
