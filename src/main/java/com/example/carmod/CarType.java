package com.example.carmod;

/**
 * Stats for the car. The hypercar is the only car in the mod now; the enum is kept so another variant
 * can be added later with one new line (plus a model, texture, recipe and lang entry).
 */
public enum CarType {
	//        id             maxSpeed accel   turn   stepHeight  (speed in blocks/tick)
	HYPERCAR("hypercar",   1.10f, 0.040f, 3.0f, 0.50f);

	public final String id;
	public final float maxSpeed;
	public final float acceleration;
	public final float handling; // degrees per tick at full grip
	public final float stepHeight;

	CarType(String id, float maxSpeed, float acceleration, float handling, float stepHeight) {
		this.id = id;
		this.maxSpeed = maxSpeed;
		this.acceleration = acceleration;
		this.handling = handling;
		this.stepHeight = stepHeight;
	}

	/** Old saves may hold ids of cars that no longer exist; they all load as the hypercar. */
	public static CarType byOrdinal(int i) {
		CarType[] all = values();
		return all[Math.floorMod(i, all.length)];
	}
}
