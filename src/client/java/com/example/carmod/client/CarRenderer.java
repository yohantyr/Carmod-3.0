package com.example.carmod.client;

import com.example.carmod.CarMod;
import com.example.carmod.CarType;
import com.example.carmod.entity.CarEntity;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import java.util.EnumMap;
import java.util.Map;
import net.minecraft.client.renderer.SubmitNodeCollector;
import net.minecraft.client.renderer.entity.EntityRenderer;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.state.CameraRenderState;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.resources.Identifier;
import net.minecraft.util.Mth;

public class CarRenderer extends EntityRenderer<CarEntity, CarRenderState> {
	private static final Map<CarType, Identifier> TEXTURES = new EnumMap<>(CarType.class);

	static {
		for (CarType type : CarType.values()) {
			TEXTURES.put(type, CarMod.id("textures/entity/car/" + type.id + ".png"));
		}
	}

	private final HypercarModel model;

	public CarRenderer(EntityRendererProvider.Context context) {
		super(context);
		this.model = new HypercarModel(context.bakeLayer(HypercarModel.LAYER));
		this.shadowRadius = 1.6f;
	}

	@Override
	public CarRenderState createRenderState() {
		return new CarRenderState();
	}

	@Override
	public void extractRenderState(CarEntity car, CarRenderState state, float partialTick) {
		super.extractRenderState(car, state, partialTick);
		state.carYaw = car.getYRot(partialTick);
		state.wheelSpin = Mth.lerp(partialTick, car.wheelSpinO, car.wheelSpin);
		state.carType = car.getCarType();
	}

	@Override
	public void submit(CarRenderState state, PoseStack poseStack, SubmitNodeCollector collector, CameraRenderState cameraState) {
		poseStack.pushPose();
		poseStack.mulPose(Axis.YP.rotationDegrees(180.0f - state.carYaw));
		poseStack.scale(-1.0f, -1.0f, 1.0f);
		poseStack.translate(0.0f, -1.501f, 0.0f);
		// shift the model forward so the cockpit (driver seat) sits on the entity origin
		poseStack.translate(0.0f, 0.0f, -HypercarModel.COCKPIT_Z_BLOCKS);

		this.model.setupAnim(state);
		collector.submitModel(
			this.model, state, poseStack,
			this.model.renderType(TEXTURES.get(state.carType)),
			state.lightCoords, OverlayTexture.NO_OVERLAY, state.outlineColor, null
		);

		poseStack.popPose();
		super.submit(state, poseStack, collector, cameraState);
	}
}
