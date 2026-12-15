package com.example.carmod.entity;

import com.example.carmod.CarType;
import com.example.carmod.ModItems;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.Mth;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.MoverType;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.storage.ValueInput;
import net.minecraft.world.level.storage.ValueOutput;
import net.minecraft.world.phys.Vec3;

public class CarEntity extends Entity {
	private static final EntityDataAccessor<Integer> DATA_TYPE =
		SynchedEntityData.defineId(CarEntity.class, EntityDataSerializers.INT);

	/** Signed forward speed in blocks/tick (only meaningful on the driver's client). */
	private float speed;

	// Wheel animation (computed on every side from observed movement).
	public float wheelSpin;
	public float wheelSpinO;
	private double lastX, lastZ;
	private boolean trackingInit;

	public CarEntity(EntityType<? extends CarEntity> type, Level level) {
		super(type, level);
	}

	// ---- data ----------------------------------------------------------------

	@Override
	protected void defineSynchedData(SynchedEntityData.Builder builder) {
		builder.define(DATA_TYPE, 0);
	}

	public CarType getCarType() {
		return CarType.byOrdinal(this.entityData.get(DATA_TYPE));
	}

	public void setCarType(CarType type) {
		this.entityData.set(DATA_TYPE, type.ordinal());
	}

	@Override
	protected void readAdditionalSaveData(ValueInput input) {
		this.entityData.set(DATA_TYPE, input.getIntOr("CarType", 0));
	}

	@Override
	protected void addAdditionalSaveData(ValueOutput output) {
		output.putInt("CarType", this.entityData.get(DATA_TYPE));
	}

	// ---- riding / interaction ---------------------------------------------------

	@Override
	public LivingEntity getControllingPassenger() {
		return this.getFirstPassenger() instanceof LivingEntity living ? living : null;
	}

	@Override
	protected boolean canAddPassenger(Entity passenger) {
		return this.getPassengers().isEmpty();
	}

	@Override
	public boolean isPickable() {
		return !this.isRemoved();
	}

	/** Punch the car to pick it back up as an item. */
	@Override
	public boolean hurtServer(ServerLevel level, DamageSource source, float amount) {
		if (this.isRemoved()) {
			return false;
		}
		if (source.getEntity() instanceof Player) {
			this.spawnAtLocation(level, new ItemStack(ModItems.CAR_ITEMS.get(this.getCarType())));
			this.discard();
			return true;
		}
		return false;
	}

	/** How tall a block the car can drive up without jumping. */
	public float maxUpStep() {
		return this.getCarType().stepHeight;
	}

	// ---- driving ------------------------------------------------------------------

	@Override
	public void tick() {
		super.tick();

		if (!trackingInit) {
			lastX = getX();
			lastZ = getZ();
			trackingInit = true;
		}

		LivingEntity controller = this.getControllingPassenger();
		if (controller instanceof Player driver && this.level().isClientSide() && driver.isLocalPlayer()) {
			// The driving player's client is authoritative (like boats); position is sent to the server.
			drive(driver);
		} else {
			speed *= 0.8f;
			if (!this.level().isClientSide() && controller == null) {
				fallWhenParked();
			}
		}

		updateWheels();
	}

	private void drive(Player driver) {
		CarType type = this.getCarType();
		float throttle = driver.zza; // W = +1, S = -1
		float steer = driver.xxa;    // A = +1 (left), D = -1 (right)

		if (throttle > 0) {
			speed += type.acceleration * throttle;
		} else if (throttle < 0) {
			speed += type.acceleration * 1.2f * throttle; // brakes first, then reverses
		} else {
			speed *= 0.97f; // coast
		}
		speed *= 0.99f;
		speed = Mth.clamp(speed, -type.maxSpeed * 0.3f, type.maxSpeed);

		if (Math.abs(speed) > 0.005f) {
			float grip = Mth.clamp(Math.abs(speed) / 0.12f, 0f, 1f);
			this.setYRot(this.getYRot() - steer * type.handling * grip * Math.signum(speed));
		}

		float rad = this.getYRot() * Mth.DEG_TO_RAD;
		double vy = this.onGround() ? -0.05 : this.getDeltaMovement().y - 0.08;
		Vec3 motion = new Vec3(-Mth.sin(rad) * speed, vy, Mth.cos(rad) * speed);
		this.setDeltaMovement(motion);
		this.move(MoverType.SELF, motion);

		if (this.horizontalCollision) {
			speed *= 0.5f;
		}
	}

	private void fallWhenParked() {
		double vy = this.onGround() ? -0.05 : this.getDeltaMovement().y - 0.08;
		this.setDeltaMovement(0, vy, 0);
		this.move(MoverType.SELF, this.getDeltaMovement());
	}

	private void updateWheels() {
		double dx = getX() - lastX;
		double dz = getZ() - lastZ;
		float dist = (float) Math.sqrt(dx * dx + dz * dz);
		float rad = getYRot() * Mth.DEG_TO_RAD;
		double forward = -Mth.sin(rad) * dx + Mth.cos(rad) * dz;
		wheelSpinO = wheelSpin;
		wheelSpin += (forward >= 0 ? 1f : -1f) * dist * 230f; // ~360 deg per 1.57 blocks (radius 0.25)
		lastX = getX();
		lastZ = getZ();
	}
}
