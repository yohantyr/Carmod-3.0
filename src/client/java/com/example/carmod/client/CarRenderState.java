package com.example.carmod.client;

import com.example.carmod.CarType;
import net.minecraft.client.renderer.entity.state.EntityRenderState;

public class CarRenderState extends EntityRenderState {
	public float carYaw;
	public float wheelSpin;
	public CarType carType = CarType.HYPERCAR;
}
