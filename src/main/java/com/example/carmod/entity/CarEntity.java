package com.example.carmod.entity;

import com.example.carmod.CarType;
import com.example.carmod.ModItems;
import com.example.carmod.ModSounds;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundSource;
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
	/** Tank size in fuel units. Driving burns 1-4 units per tick, so a full tank lasts roughly 2-7 minutes. */
	public static final int FUEL_MAX = 9000;
	/** Number of paint jobs: 0 = factory graphite, 1-16 = the 16 dye colours. */
	public static final int COLOR_COUNT = 17;
	public static final int NITRO_MAX = 600; // ticks

	private static final EntityDataAccessor<Integer> DATA_TYPE =
		SynchedEntityData.defineId(CarEntity.class, EntityDataSerializers.INT);
	private static final EntityDataAccessor<Integer> DATA_FUEL =
		SynchedEntityData.defineId(CarEntity.class, EntityDataSerializers.INT);
	private static final EntityDataAccessor<Integer> DATA_COLOR =
		SynchedEntityData.defineId(CarEntity.class, EntityDataSerializers.INT);
	private static final EntityDataAccessor<Integer> DATA_NITRO =
		SynchedEntityData.defineId(CarEntity.class, EntityDataSerializers.INT);

	/** Signed forward speed in blocks/tick (only meaningful on the driver's client). */
	private float speed;

	// Wheel animation (computed on every side from observed movement).
	public float wheelSpin;
	public float wheelSpinO;
	private double lastX, lastZ;
	private boolean trackingInit;
	/** Blocks moved last tick, measured the same way on server and client. */
	private float observedSpeed;
	/** Server-side: ticks until the horn can sound again. */
	private int hornCooldown;

	public CarEntity(EntityType<? extends CarEntity> type, Level level) {
		super(type, level);
	}

	// ---- data ----------------------------------------------------------------

	@Override
	protected void defineSynchedData(SynchedEntityData.Builder builder) {
		builder.define(DATA_TYPE, 0);
		builder.define(DATA_FUEL, FUEL_MAX / 4);
		builder.define(DATA_COLOR, 0);
		builder.define(DATA_NITRO, 0);
	}

	// ---- fuel / paint / nitro ----------------------------------------------------

	public int getFuel() {
		return this.entityData.get(DATA_FUEL);
	}

	public void setFuel(int value) {
		this.entityData.set(DATA_FUEL, Mth.clamp(value, 0, FUEL_MAX));
	}

	/** Adds fuel and returns how much actually fit. */
	public int addFuel(int amount) {
		int before = getFuel();
		setFuel(before + amount);
		return getFuel() - before;
	}

	public int getColorIndex() {
		return this.entityData.get(DATA_COLOR);
	}

	public void setColorIndex(int index) {
		this.entityData.set(DATA_COLOR, Math.floorMod(index, COLOR_COUNT));
	}

	public int getNitro() {
		return this.entityData.get(DATA_NITRO);
	}

	public void addNitro(int ticks) {
		this.entityData.set(DATA_NITRO, Mth.clamp(getNitro() + ticks, 0, NITRO_MAX));
	}

	/** Signed forward speed in blocks per tick (accurate on the driver's client). */
	public float getSpeed() {
		return speed;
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
		this.entityData.set(DATA_FUEL, Mth.clamp(input.getIntOr("Fuel", FUEL_MAX / 4), 0, FUEL_MAX));
		this.entityData.set(DATA_COLOR, Math.floorMod(input.getIntOr("Color", 0), COLOR_COUNT));
	}

	@Override
	protected void addAdditionalSaveData(ValueOutput output) {
		output.putInt("CarType", this.entityData.get(DATA_TYPE));
		output.putInt("Fuel", this.entityData.get(DATA_FUEL));
		output.putInt("Color", this.entityData.get(DATA_COLOR));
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

		if (!this.level().isClientSide()) {
			serverTick(controller);
		}
	}

	/** Fuel burn, nitro countdown and road-kill. Runs on the server only. */
	private void serverTick(LivingEntity controller) {
		int boost = getNitro();
		if (boost > 0) {
			this.entityData.set(DATA_NITRO, boost - 1);
		}
		if (hornCooldown > 0) {
			hornCooldown--;
		}
		if (controller == null) {
			return;
		}
		// Horn: the driver presses Jump (space). The server already receives the player's input while riding.
		if (hornCooldown == 0 && controller instanceof ServerPlayer sp && sp.getLastClientInput().jump()) {
			hornCooldown = 18;
			this.level().playSound(null, this.blockPosition(), ModSounds.HORN, SoundSource.PLAYERS, 4.0f, 1.0f);
		}
		CarType type = this.getCarType();
		if (controller instanceof Player p && !p.getAbilities().instabuild && observedSpeed > 0.01f) {
			float frac = Mth.clamp(observedSpeed / type.maxSpeed, 0f, 1.5f);
			int use = Math.round((1.0f + 3.0f * frac) * (boost > 0 ? 2.0f : 1.0f));
			setFuel(getFuel() - use);
		}
		if (observedSpeed > 0.35f && this.level() instanceof ServerLevel sl) {
			float rad = getYRot() * Mth.DEG_TO_RAD;
			double fx = -Mth.sin(rad);
			double fz = Mth.cos(rad);
			for (Entity e : sl.getEntities(this, getBoundingBox().inflate(0.25), t -> t instanceof LivingEntity && t != controller && !t.isPassenger())) {
				if (e instanceof LivingEntity target) {
					target.hurtServer(sl, sl.damageSources().generic(), observedSpeed * 18.0f);
					target.push(fx * observedSpeed * 1.6, 0.3, fz * observedSpeed * 1.6);
				}
			}
		}
	}

	private void drive(Player driver) {
		CarType type = this.getCarType();
		float throttle = driver.zza; // W = +1, S = -1
		float steer = driver.xxa;    // A = +1 (left), D = -1 (right)

		boolean hasFuel = driver.getAbilities().instabuild || getFuel() > 0;
		boolean boosted = getNitro() > 0;
		float accel = type.acceleration * (boosted ? 2.0f : 1.0f);
		float topSpeed = type.maxSpeed * (boosted ? 1.5f : 1.0f);

		if (!hasFuel) {
			speed *= throttle < 0 ? 0.93f : 0.985f; // out of gas: coast, brakes still work
		} else if (throttle > 0) {
			speed += accel * throttle;
		} else if (throttle < 0) {
			speed += accel * 1.2f * throttle; // brakes first, then reverses
		} else {
			speed *= 0.97f; // coast
		}
		speed *= 0.99f;
		speed = Mth.clamp(speed, -type.maxSpeed * 0.3f, topSpeed);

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
		observedSpeed = dist;
		wheelSpinO = wheelSpin;
		wheelSpin += (forward >= 0 ? 1f : -1f) * dist * 230f; // ~360 deg per 1.57 blocks (radius 0.25)
		lastX = getX();
		lastZ = getZ();
	}
}
