--!nonstrict
-- story-machine shot runtime (client side of the Roblox backend). Lives in ReplicatedStorage.SM_Shot; sm/roblox_render.py
-- pushes it, starts a playtest and calls it on the CLIENT once per shot:
--   Shot.setup()                       hide CoreGui, take the camera
--   Shot.still(plan, 0.5)              the shot frozen at t (0..1 of the shot) for a still
--   Shot.run(plan, seconds, rate)      MAGENTA flash, the shot, GREEN flash (the recording is cut at the markers).
--                                      rate < 1 plays it in slow motion (everything: camera, clips, particles, effects)
--                                      so the recorder gets enough frames; frames_from_capture squeezes it back.
-- plan (built by roblox_render.shot_plan):
--   faces = {Model = expr}, poses = {Model = pose}, hidden = {Model = bool}, lighting = "day" | "golden" | "night" | ...,
--   lights = {path = bool}, light_cues = {{at, lights}}, camera = {...},
--   acts = {Model = {at = path | {x,y,z[,yaw]}, turn = deg, walk = {to = path | {x,y,z}, during = {a,b}},
--                    float = {h = studs, during}, scale = {s, during}, tint = {color = {r,g,b}, amount, during},
--                    fx = {kind = "sparkle" | "poof", at = 0..1}, icon = {kind, at = 0..1}}},
--   flash = {at = 0..1, seconds, color = {r,g,b}}, shake = {at = 0..1, seconds, strength}
-- flash/shake/icon belong to their own shot only (nothing carries over).
--   cuts = {{at = 0..1, camera = {...}}}: the camera switches during the shot; each framing runs its own move
--   vfx = {{kind, at/from/to = point, during = {a,b}, ...}} (vfx.luau), scenery = {path = {hidden = bool, shift = {x,y,z},
--   during = {a,b}}}: show/hide or slide a piece of the set (carries over; shift is measured from where it was built)
-- Character state (position, facing, float height, size, tint, pose) carries over from shot to shot.
-- R15 characters are animated with Roblox's own avatar clips (idle, walk, sit, wave, point, cheer, laugh, dance);
-- R6 characters (old places) are posed joint by joint.
-- Camera: target (model / instance path) + angle/dist/height around the target's facing, or explicit from/look points;
-- fov (vertical, default 50) / fov_end zooms the lens over the move. The camera follows a moving target.
-- move = push_in | pull_out | pan_left | pan_right | tilt_up | tilt_down | orbit | rise | drop | static.

local RunService = game:GetService("RunService")
local Players = game:GetService("Players")
local StarterGui = game:GetService("StarterGui")
local Lighting = game:GetService("Lighting")
local Faces = require(script.Parent:WaitForChild("SM_Faces"))
local Models = require(script.Parent:WaitForChild("SM_Models")) -- asset-forge props and creatures

local Vfx = require(script.Parent:WaitForChild("SM_Vfx")) -- fire, memories, shockwaves, crystals...

local Shot = {}

-- R15 avatars (the default): Roblox's own avatar animations (idle breathing, walk, sit, emotes) + joint offsets on
-- top for poses no clip covers. Joint offsets = {x, z} degrees about the joint frame (torso-aligned): +x = forward
-- (arms raise forward, elbows bend up), -x on knees = bend; +z = right arm out, -z = left arm out.
local R15_ANIMS = { idle = 507766388, walk = 507777826, sit = 2506281703, wave = 507770239, point = 507770453,
	cheer = 507770677, laugh = 507770818, dance = 507771019 }
local R15_POSES = {
	stand = { anim = "idle" },
	sit = { anim = "sit" },
	point = { anim = "point", hold = 0.45 }, -- freeze the emote with the arm out
	wave = { anim = "wave" },
	cheer = { anim = "cheer" },
	laugh = { anim = "laugh" },
	dance = { anim = "dance" },
	arms_out = { anim = "idle", joints = { RightShoulder = { 0, 78 }, LeftShoulder = { 0, -78 },
		RightElbow = { 20, 0 }, LeftElbow = { 20, 0 } } },
	scared = { anim = "idle", joints = { RightShoulder = { 115, 30 }, LeftShoulder = { 115, -30 },
		RightElbow = { 85, 0 }, LeftElbow = { 85, 0 }, Waist = { -8, 0 }, RightKnee = { -12, 0 }, LeftKnee = { -12, 0 } } },
	-- pitch = the whole body tips over (90 = on their back, -90 = face down; feet towards where they were facing);
	-- low = root height above the ground in studs at scale 1 (instead of standing height)
	lie = { anim = "idle", pitch = 90, low = 0.55, joints = { RightShoulder = { 0, 28 }, LeftShoulder = { 0, -28 } } },
	lie_front = { anim = "idle", pitch = -90, low = 0.55, joints = { RightShoulder = { 0, 35 }, LeftShoulder = { 0, -35 } } },
	kneel = { anim = "idle", drop = 0.3, joints = { RightKnee = { -88, 0 }, LeftKnee = { -88, 0 }, Waist = { -6, 0 } } },
}
local R15_JOINTS = { "RightShoulder", "LeftShoulder", "RightElbow", "LeftElbow", "RightHip", "LeftHip", "RightKnee",
	"LeftKnee", "Waist" }
-- floating characters let their legs hang (knees bent, feet back), scaled in with the float height
local FLOAT_LEGS = { RightHip = { 14, 0 }, LeftHip = { 4, 0 }, RightKnee = { -48, 0 }, LeftKnee = { -28, 0 } }

-- R6 (old places, avatar "rig": "R6"): no clips; each joint rotates about its rest Z axis (right +deg = forward/up)
local R6_POSES = {
	stand = {},
	sit = { ["Right Hip"] = 90, ["Left Hip"] = -90, ["Right Shoulder"] = 25, ["Left Shoulder"] = -25 },
	point = { ["Right Shoulder"] = 100 },
	arms_out = { ["Right Shoulder"] = 70, ["Left Shoulder"] = -70 },
	scared = { ["Right Shoulder"] = 140, ["Left Shoulder"] = -140 },
	cheer = { ["Right Shoulder"] = 170, ["Left Shoulder"] = -170 },
	laugh = { ["Right Shoulder"] = 30, ["Left Shoulder"] = -30 },
	dance = { ["Right Shoulder"] = 150, ["Left Shoulder"] = -40 },
	wave = { ["Right Shoulder"] = 160 },
	lie = {}, lie_front = {}, kneel = {}, -- R15 only
}
local R6_JOINTS = { "Right Shoulder", "Left Shoulder", "Right Hip", "Left Hip" }
Shot.POSES = R15_POSES

-- lighting presets (client-side Lighting; a shot's "lighting" stays until another shot changes it)
local LOOKS = {
	day = { ClockTime = 14.6, GeographicLatitude = 30, Brightness = 3.2, Ambient = Color3.fromRGB(108, 108, 120),
		OutdoorAmbient = Color3.fromRGB(122, 126, 144), ExposureCompensation = 0.42,
		atmo = { 0.24, Color3.fromRGB(205, 222, 250), Color3.fromRGB(110, 120, 142), 0 },
		cc = { 0.2, -0.04, Color3.fromRGB(255, 245, 234) }, bloom = { 0.35, 1.6 } },
	golden = { ClockTime = 17.4, Brightness = 2.4, Ambient = Color3.fromRGB(120, 105, 100),
		OutdoorAmbient = Color3.fromRGB(150, 128, 118), ExposureCompensation = 0.1,
		atmo = { 0.3, Color3.fromRGB(255, 205, 160), Color3.fromRGB(150, 110, 90), 0.4 },
		cc = { 0.05, 0.2, Color3.fromRGB(255, 238, 220) }, bloom = { 0.5, 1.4 } },
	indoor = { ClockTime = 13, Brightness = 1.6, Ambient = Color3.fromRGB(135, 130, 125),
		OutdoorAmbient = Color3.fromRGB(150, 150, 160), ExposureCompensation = 0.15,
		atmo = { 0.1, Color3.fromRGB(220, 225, 235), Color3.fromRGB(120, 120, 130), 0 },
		cc = { 0.04, 0.18, Color3.fromRGB(255, 248, 238) }, bloom = { 0.3, 1.6 } },
	moonlight = { ClockTime = 0.5, Brightness = 2.6, Ambient = Color3.fromRGB(88, 102, 158), -- night you can see in
		OutdoorAmbient = Color3.fromRGB(96, 112, 172), ExposureCompensation = 0.55,
		atmo = { 0.28, Color3.fromRGB(70, 96, 170), Color3.fromRGB(40, 54, 110), 0.6 },
		cc = { 0.12, 0.1, Color3.fromRGB(214, 226, 255) }, bloom = { 0.5, 1.5 } },
	overcast = { ClockTime = 13, Brightness = 1.7, Ambient = Color3.fromRGB(122, 126, 136), -- flat grey daylight, calm or sad
		OutdoorAmbient = Color3.fromRGB(140, 146, 160), ExposureCompensation = 0.5,
		atmo = { 0.34, Color3.fromRGB(190, 198, 212), Color3.fromRGB(120, 126, 140), 0.9 },
		cc = { 0.06, -0.3, Color3.fromRGB(236, 240, 248) }, bloom = { 0.25, 1.7 } },
	dawn = { ClockTime = 6.1, GeographicLatitude = 20, Brightness = 2.2, Ambient = Color3.fromRGB(120, 108, 126),
		OutdoorAmbient = Color3.fromRGB(150, 128, 140), ExposureCompensation = 0.3,
		atmo = { 0.36, Color3.fromRGB(255, 196, 176), Color3.fromRGB(170, 120, 130), 1.1 },
		cc = { 0.1, 0.1, Color3.fromRGB(255, 226, 214) }, bloom = { 0.55, 1.3 } },
	dusk = { ClockTime = 18.3, GeographicLatitude = 20, Brightness = 1.6, Ambient = Color3.fromRGB(96, 84, 116),
		OutdoorAmbient = Color3.fromRGB(120, 96, 128), ExposureCompensation = 0.3,
		atmo = { 0.34, Color3.fromRGB(236, 150, 150), Color3.fromRGB(120, 80, 110), 1 },
		cc = { 0.14, 0.15, Color3.fromRGB(255, 218, 226) }, bloom = { 0.6, 1.3 } },
	eerie = { ClockTime = 15.5, Brightness = 1.3, Ambient = Color3.fromRGB(84, 104, 98), -- sick green-grey day for dread
		OutdoorAmbient = Color3.fromRGB(96, 116, 110), ExposureCompensation = 0.2,
		atmo = { 0.42, Color3.fromRGB(150, 176, 166), Color3.fromRGB(70, 90, 84), 1.4 },
		cc = { 0.2, -0.35, Color3.fromRGB(214, 238, 226) }, bloom = { 0.3, 1.6 } },
	lamplit = { ClockTime = 20, Brightness = 1.2, Ambient = Color3.fromRGB(150, 112, 84), -- warm cosy evening room or street
		OutdoorAmbient = Color3.fromRGB(110, 90, 100), ExposureCompensation = 0.45,
		atmo = { 0.2, Color3.fromRGB(255, 190, 130), Color3.fromRGB(120, 80, 60), 0.4 },
		cc = { 0.08, 0.15, Color3.fromRGB(255, 226, 196) }, bloom = { 0.8, 1.2 } },
	night = { ClockTime = 0.5, Brightness = 0.8, Ambient = Color3.fromRGB(34, 38, 54),
		OutdoorAmbient = Color3.fromRGB(40, 46, 70), ExposureCompensation = 0,
		atmo = { 0.38, Color3.fromRGB(40, 46, 66), Color3.fromRGB(20, 22, 34), 1.2 },
		cc = { 0, 0, Color3.new(1, 1, 1) }, bloom = { 1, 2 } },
}

-- effects: extra touches over the preset, per shot or set (list of names)
local function applyEffects(list)
	local cc = Lighting:FindFirstChild("SM_Grade")
	local atmo = Lighting:FindFirstChildOfClass("Atmosphere")
	local bloom = Lighting:FindFirstChildOfClass("BloomEffect")
	local rays = Lighting:FindFirstChild("SM_Rays") or Instance.new("SunRaysEffect")
	rays.Name, rays.Intensity, rays.Spread, rays.Enabled = "SM_Rays", 0, 0.6, false
	rays.Parent = Lighting
	local blur = Lighting:FindFirstChild("SM_Soft") or Instance.new("BlurEffect")
	blur.Name, blur.Size, blur.Enabled = "SM_Soft", 0, false
	blur.Parent = Lighting
	for _, e in list or {} do
		if e == "sunrays" then
			rays.Intensity, rays.Spread, rays.Enabled = 0.32, 0.95, true
		elseif e == "mist" then
			atmo.Density, atmo.Haze = math.min(atmo.Density + 0.22, 0.6), atmo.Haze + 1.6
			atmo.Color = atmo.Color:Lerp(Color3.fromRGB(220, 226, 236), 0.5)
		elseif e == "glow" then
			bloom.Intensity, bloom.Threshold = bloom.Intensity * 1.8 + 0.2, 0.9
		elseif e == "cold" then
			cc.TintColor, cc.Saturation = cc.TintColor:Lerp(Color3.fromRGB(190, 215, 255), 0.6), cc.Saturation - 0.1
		elseif e == "warm" then
			cc.TintColor, cc.Saturation = cc.TintColor:Lerp(Color3.fromRGB(255, 222, 180), 0.6), cc.Saturation + 0.08
		elseif e == "desaturate" then
			cc.Saturation -= 0.45
		elseif e == "vivid" then
			cc.Saturation, cc.Contrast = cc.Saturation + 0.3, cc.Contrast + 0.1
		elseif e == "contrast" then
			cc.Contrast += 0.25
		elseif e == "dim" then
			Lighting.ExposureCompensation -= 0.5
			Lighting.Brightness *= 0.7
		elseif e == "bright" then
			Lighting.ExposureCompensation += 0.4
		elseif e == "soft" then
			blur.Size, blur.Enabled = 3, true
			bloom.Intensity = bloom.Intensity * 1.5 + 0.2
		else
			error("unknown effect " .. tostring(e))
		end
	end
end

local curLook = "day"
local function setLook(name: string, effects)
	curLook = name
	local L = LOOKS[name]
	assert(L, "unknown lighting " .. name)
	for _, k in { "ClockTime", "Brightness", "Ambient", "OutdoorAmbient", "ExposureCompensation" } do
		Lighting[k] = L[k]
	end
	Lighting.GeographicLatitude = L.GeographicLatitude or 0 -- angles the sun so shadows fall beside the subject
	Lighting.GlobalShadows = true
	local atmo = Lighting:FindFirstChildOfClass("Atmosphere") or Instance.new("Atmosphere", Lighting)
	atmo.Density, atmo.Color, atmo.Decay, atmo.Haze = L.atmo[1], L.atmo[2], L.atmo[3], L.atmo[4]
	atmo.Offset = 0
	local cc = Lighting:FindFirstChild("SM_Grade") or Instance.new("ColorCorrectionEffect")
	cc.Name = "SM_Grade"
	cc.Contrast, cc.Saturation, cc.TintColor = L.cc[1], L.cc[2], L.cc[3]
	cc.Parent = Lighting
	local bloom = Lighting:FindFirstChildOfClass("BloomEffect")
	if bloom then
		bloom.Intensity, bloom.Threshold = L.bloom[1], L.bloom[2]
	end
	for _, e in Lighting:GetChildren() do
		if e:IsA("DepthOfFieldEffect") then
			e.Enabled = false
		end
	end
	-- soft background blur behind the subject; the camera keeps FocusDistance on it (focus() below)
	local depth = Lighting:FindFirstChild("SM_Depth") or Instance.new("DepthOfFieldEffect")
	depth.Name, depth.NearIntensity, depth.FarIntensity = "SM_Depth", 0, 0.3
	depth.Enabled = true
	depth.Parent = Lighting
	applyEffects(effects)
end

local function focus(dist: number)
	local depth = Lighting:FindFirstChild("SM_Depth")
	if depth then
		depth.FocusDistance = dist
		depth.InFocusRadius = dist * 0.3 + 4
	end
end

local camCF = CFrame.new()
local camFov = 50
local animators: { RBXScriptConnection } = {}

function Shot.setup()
	pcall(function()
		StarterGui:SetCoreGuiEnabled(Enum.CoreGuiType.All, false)
	end)
	Models.load()
	local cam = workspace.CurrentCamera
	RunService:BindToRenderStep("SM_Camera", Enum.RenderPriority.Last.Value + 1, function()
		cam.CameraType = Enum.CameraType.Scriptable -- the default camera module keeps resetting it
		cam.FieldOfView = camFov
		cam.CFrame = camCF
	end)
	return tostring(cam.ViewportSize)
end

local function find(path: string): Instance?
	local node: Instance? = workspace
	for part in string.gmatch(path, "[^/]+") do
		node = node and node:FindFirstChild(part)
	end
	return node
end

local function ease(t: number): number
	return 0.5 - 0.5 * math.cos(math.pi * math.clamp(t, 0, 1))
end

local function window(during, t: number): number
	local a, b = 0, 1
	if during then
		a, b = during[1] or 0, during[2] or 1
	end
	if b <= a then
		return if t >= a then 1 else 0
	end
	return ease((t - a) / (b - a))
end

---------------------------------------------------------------------------------------------------------- characters
-- state per model: feet (ground point under the character), yaw (deg, 0 = facing -Z), lift (float height),
-- scale, tint amount/colour, pose name. The root is placed from it: root = feet + (0, rootH*scale + lift + bob, 0),
-- rootH = root height above the soles at scale 1 (R6: 3; R15: measured by the builder, attribute SM_RootH).
local states = {}
local shotSeconds = 3 -- length of the shot being run (walk clip speed)
local rate = 1 -- playback speed while recording (< 1 = slow motion); anything timed in real seconds uses it

local function yawOf(cf: CFrame): number
	local l = cf.LookVector
	return math.deg(math.atan2(-l.X, -l.Z))
end

local function isR15(model: Model): boolean
	return model:FindFirstChild("UpperTorso") ~= nil
end

local function rootHOf(model: Model, root: BasePart): number
	local h = model:GetAttribute("SM_RootH")
	if type(h) == "number" then
		return h
	end
	if not isR15(model) then
		return 3
	end
	local low = math.huge -- lowest sole, measured now (before any clip moves the legs)
	for _, n in { "LeftFoot", "RightFoot" } do
		local f = model:FindFirstChild(n) :: BasePart?
		if f then
			low = math.min(low, f.Position.Y - f.Size.Y / 2)
		end
	end
	return (root.Position.Y - low) / model:GetScale()
end

local function stateOf(model: Model)
	local s = states[model]
	if not s then
		local root = model:FindFirstChild("HumanoidRootPart") :: BasePart
		local sc = model:GetScale()
		local rh = rootHOf(model, root)
		s = { feet = root.Position - Vector3.new(0, rh * sc, 0), yaw = yawOf(root.CFrame), baseYaw = yawOf(root.CFrame),
			lift = 0, scale = sc, tint = 0, tintColor = Color3.new(0.5, 0.5, 0.5), pose = "stand", rootH = rh,
			r15 = isR15(model) and not model:GetAttribute("SM_Creature"), creature = model:GetAttribute("SM_Creature"),
			legK = 0, joints = {}, clips = {},
			-- sitting (builder measurements, scale 1): root above the thigh bottoms, root -> back of the hips
			sitH = model:GetAttribute("SM_SitH") or (if isR15(model) then 1.25 else 1),
			sitBack = model:GetAttribute("SM_SitBack") or 0.5,
			seat = nil } -- {pos = seat surface at its back edge} while on a seat spot
		if s.creature then
			s.pose = "idle" -- a creature's pose is the name of one of its asset-forge clips
		end
		states[model] = s
	end
	return s
end

-- a joint's adjustable frame: Motor6D.C0, or Attachment0.CFrame of an AnimationConstraint (current R15 rigs). The rest
-- frame is read from the model itself and re-scaled to its current size (fixed offsets left gaps at the shoulders and
-- hips of scaled characters).
local function jointOf(model: Model, s, name: string)
	local j = s.joints[name]
	if j == nil then
		j = false
		for _, d in model:GetDescendants() do
			if d.Name == name and d:IsA("Motor6D") then
				j = { obj = d, prop = "C0", rest = d.C0 }
			elseif d.Name == name and d:IsA("AnimationConstraint") and d.Attachment0 then
				j = { obj = d.Attachment0, prop = "CFrame", rest = d.Attachment0.CFrame }
			end
			if j then
				j.restScale = model:GetScale()
				break
			end
		end
		s.joints[name] = j
	end
	return j or nil
end

local function setJoint(model: Model, s, name: string, rot: CFrame)
	local j = jointOf(model, s, name)
	if j then
		local k = model:GetScale() / j.restScale
		j.obj[j.prop] = CFrame.new(j.rest.Position * k) * j.rest.Rotation * rot
	end
end

-- R15: pose offsets + hanging legs while floating (legK 0..1)
local function applyJoints(model: Model, s)
	local spec = R15_POSES[s.pose] or R15_POSES.stand
	local pj = spec.joints or {}
	local legK = if s.pose == "sit" or spec.pitch or spec.drop then 0 else s.legK
	for _, name in R15_JOINTS do
		local a = pj[name] or { 0, 0 }
		local f = FLOAT_LEGS[name] or { 0, 0 }
		local x, z = a[1] + f[1] * legK, a[2] + f[2] * legK
		setJoint(model, s, name, CFrame.Angles(math.rad(x), 0, math.rad(z)))
	end
end

local function clip(model: Model, s, name: string): AnimationTrack
	local tr = s.clips[name]
	if not tr then
		local hum = model:FindFirstChildOfClass("Humanoid") :: Humanoid
		local an = hum:FindFirstChildOfClass("Animator") or Instance.new("Animator", hum)
		local a = Instance.new("Animation")
		a.AnimationId = "rbxassetid://" .. R15_ANIMS[name]
		tr = (an :: Animator):LoadAnimation(a)
		s.clips[name] = tr
	end
	return tr
end

-- play one looping clip on a character (fading out the one before); hold = freeze at that share of the clip
local function playClip(model: Model, s, name: string, hold: number?)
	local tr = clip(model, s, name)
	if s.track and s.track ~= tr then
		s.track:Stop(0.25 / rate)
	end
	s.track = tr
	tr.Looped = hold == nil
	if not tr.IsPlaying then
		tr:Play(0.25 / rate)
	end
	tr:AdjustSpeed(rate)
	if hold then
		task.spawn(function()
			local t0 = os.clock()
			while tr.Length == 0 and os.clock() - t0 < 3 do
				task.wait()
			end
			tr.TimePosition = tr.Length * hold
			tr:AdjustSpeed(0)
		end)
	end
end

local function pose(model: Model, name: string)
	local s = stateOf(model)
	if s.creature then
		s.pose = if name == "stand" then "idle" else name
		return
	end
	if s.r15 then
		assert(R15_POSES[name], model.Name .. ": unknown pose " .. name)
		s.pose = name
		applyJoints(model, s)
		if not s.walking then
			local spec = R15_POSES[name]
			playClip(model, s, spec.anim, spec.hold)
		end
		return
	end
	local angles = R6_POSES[name]
	assert(model:FindFirstChild("Torso") and angles, model.Name .. ": no R6 torso or unknown pose " .. name)
	s.pose = name
	for _, joint in R6_JOINTS do
		setJoint(model, s, joint, CFrame.Angles(0, 0, math.rad(angles[joint] or 0)))
	end
	if name == "wave" then
		table.insert(animators, RunService.RenderStepped:Connect(function()
			local swing = math.sin(os.clock() * rate * 9) * 0.35 -- forearm-less R6: swing the raised arm sideways
			setJoint(model, s, "Right Shoulder", CFrame.Angles(0, 0, math.rad(160)) * CFrame.Angles(swing, 0, 0))
		end))
	end
end

-- walking: R15 plays Roblox's walk clip at a speed matching the ground speed; R6 swings legs and arms
local function walkStart(model: Model, s, speed: number)
	s.walking = true
	if s.r15 then
		local tr = clip(model, s, "walk")
		if s.track and s.track ~= tr then
			s.track:Stop(0.15 / rate)
		end
		s.track = tr
		tr.Looped = true
		tr:Play(0.15 / rate)
		tr:AdjustSpeed(math.clamp(speed / (10 * s.scale), 0.45, 1.6) * rate)
	end
end

local function walkStep(model: Model, s, phase: number)
	if s.r15 or s.creature then
		return
	end
	local sw = math.sin(phase) * 38
	local base = R6_POSES[s.pose] or {}
	for joint, sign in { ["Right Hip"] = 1, ["Left Hip"] = 1, ["Right Shoulder"] = -1, ["Left Shoulder"] = -1 } do
		local side = if string.find(joint, "Right") then 1 else -1
		setJoint(model, s, joint, CFrame.Angles(0, 0, math.rad((base[joint] or 0) + side * sign * sw)))
	end
end

local function walkEnd(model: Model, s)
	s.walking = false
	pose(model, s.pose)
end

local function forwardOf(yaw: number): Vector3
	return Vector3.new(-math.sin(math.rad(yaw)), 0, -math.cos(math.rad(yaw)))
end

-- on a seat spot: hips rest on the seat surface with their back at its back edge (sitting), or the feet stand on
-- the seat where the hips were (any other pose, e.g. floating up off a bench)
local function seatRoot(s): Vector3
	local fwd = forwardOf(s.yaw) * (s.sitBack * s.scale)
	if s.pose == "sit" then
		return s.seat.pos + fwd + Vector3.new(0, s.sitH * s.scale, 0)
	end
	return s.seat.pos + fwd + Vector3.new(0, s.rootH * s.scale, 0)
end

local function placeRoot(model: Model, s, bob: number)
	local root = model:FindFirstChild("HumanoidRootPart") :: BasePart
	local at = s.feet + Vector3.new(0, s.rootH * s.scale, 0)
	if s.seat then
		at = seatRoot(s)
		s.feet = at - Vector3.new(0, s.rootH * s.scale, 0)
	end
	local spec = if s.r15 and not s.walking then R15_POSES[s.pose] else nil
	local tip = 0
	if spec and spec.pitch then
		tip = spec.pitch
		at = s.feet + Vector3.new(0, spec.low * s.scale, 0)
	elseif spec and spec.drop then
		at -= Vector3.new(0, spec.drop * s.rootH * s.scale, 0)
	end
	local want = CFrame.new(at + Vector3.new(0, s.lift + bob, 0)) * CFrame.Angles(0, math.rad(s.yaw), 0)
		* CFrame.Angles(math.rad(tip), 0, 0)
	model:PivotTo(want * root.CFrame:Inverse() * model:GetPivot())
end

local function spotOf(v): (Vector3, number?, boolean)
	if type(v) == "string" then
		local inst = find(v)
		assert(inst and inst:IsA("BasePart"), "spot not found: " .. v)
		local p = inst :: BasePart
		-- stand on top, face its front; seat spots (SM_Seat) mark the seat surface at its back edge
		return p.Position + Vector3.new(0, p.Size.Y / 2, 0), yawOf(p.CFrame), p:GetAttribute("SM_Seat") == true
	end
	return Vector3.new(v[1], v[2], v[3]), v[4], false
end

local function setTint(model: Model, s)
	local h = model:FindFirstChild("SM_Tint") :: Highlight?
	if s.tint <= 0.001 then
		if h then
			h:Destroy()
		end
		return
	end
	if not h then
		h = Instance.new("Highlight")
		h.Name = "SM_Tint"
		h.OutlineTransparency = 1
		h.DepthMode = Enum.HighlightDepthMode.Occluded
		h.Parent = model
	end
	h.FillColor = s.tintColor
	h.FillTransparency = 1 - 0.85 * s.tint
end

local TEX = { sparkle = "rbxasset://textures/particles/sparkles_main.dds", poof = "rbxasset://textures/particles/smoke_main.dds" }

local function burst(model: Model, kind: string)
	local root = model:FindFirstChild("HumanoidRootPart") :: BasePart
	local e = Instance.new("ParticleEmitter")
	e.Texture = TEX[kind] or TEX.sparkle
	e.Rate = 0
	e.Speed = NumberRange.new(4, 9)
	e.SpreadAngle = Vector2.new(180, 180)
	e.Lifetime = NumberRange.new(0.6, 1.2)
	e.LightEmission = if kind == "poof" then 0.2 else 1
	local k = if model:GetAttribute("SM_Creature") then 4 else 1 -- a creature needs a much bigger cloud
	e.Speed = NumberRange.new(4 * k, 9 * k)
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.8 * k), NumberSequenceKeypoint.new(1, 0) })
	e.Color = ColorSequence.new(if kind == "poof" then Color3.new(1, 1, 1) else Color3.fromRGB(255, 240, 160))
	e.Drag = 3
	e.TimeScale = rate
	e.Parent = root
	e:Emit(if kind == "poof" then 25 else 45)
	task.delay(2 / rate, function()
		e:Destroy()
	end)
end

---------------------------------------------------------------------------------------------- reaction icons
-- a pop-in mark over a head: {text, colour} (no colour = an emoji, drawn as it is). Drawn on a ScreenGui placed over
-- the head each frame: Studio's screen_capture (stills) left BillboardGuis out.
local ICONS = {
	exclaim = { "!", Color3.fromRGB(255, 214, 40) }, question = { "?", Color3.fromRGB(80, 200, 255) },
	heart = { "❤️" }, broken_heart = { "💔" }, anger = { "💢" }, sweat = { "💧" }, idea = { "💡" }, sleep = { "💤" },
}
local icons = {} -- model -> {gui, spec}

local function clearIcons()
	for _, e in icons do
		e.gui:Destroy()
	end
	table.clear(icons)
end

local function makeIcon(model: Model, spec)
	local I = ICONS[spec.kind]
	assert(I, "unknown icon " .. tostring(spec.kind))
	local gui = Instance.new("ScreenGui")
	gui.Name = "SM_Icon"
	gui.IgnoreGuiInset = true
	gui.ScreenInsets = Enum.ScreenInsets.None
	gui.DisplayOrder = 500 -- under the flash and the cut markers
	gui.ResetOnSpawn = false
	gui.Enabled = false
	local label = Instance.new("TextLabel")
	label.AnchorPoint = Vector2.new(0.5, 0.5)
	label.BackgroundTransparency = 1
	label.Text = I[1]
	-- Roblox caps text at 100 px: draw it at that size and enlarge it with a UIScale
	label.Size = UDim2.fromOffset(120, 120)
	label.TextSize = 100
	label.Font = Enum.Font.FredokaOne
	label.TextColor3 = I[2] or Color3.new(1, 1, 1)
	if I[2] then
		local stroke = Instance.new("UIStroke")
		stroke.Color = Color3.fromRGB(30, 24, 40)
		stroke.Thickness = 7
		stroke.Parent = label
	end
	local size = Instance.new("UIScale")
	size.Parent = label
	label.Parent = gui
	gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	icons[model] = { gui = gui, spec = spec, label = label, size = size }
end

-- place and pop the icons at shot time t, for the camera as it is now; clock = nil in stills (shown full size whatever
-- its "at")
local function stepIcons(t: number, clock: number?)
	local view = workspace.CurrentCamera.ViewportSize
	local aspect = view.X / view.Y
	for model, e in icons do
		local root = model:FindFirstChild("HumanoidRootPart") :: BasePart
		local head = model:FindFirstChild("SM_FaceHead") or model:FindFirstChild("Head")
		local top, w
		if model:GetAttribute("SM_Creature") then
			local cf, size = model:GetBoundingBox()
			top, w = cf.Position.Y + size.Y / 2, math.max(1.9, size.Y * 0.24)
		else
			local k = model:GetScale()
			top, w = (if head then (head :: BasePart).Position.Y else root.Position.Y + 1.5 * k) + 1.05 * k, 1.7 * k
		end
		local age = if clock then (t - (e.spec.at or 0)) * shotSeconds else 1
		local bob = if clock then math.sin(clock * 5) * 0.06 * w else 0
		local rel = camCF:PointToObjectSpace(Vector3.new(root.Position.X, top + w * 0.55 + bob, root.Position.Z))
		local tall = 2 * -rel.Z * math.tan(math.rad(camFov) / 2) -- studs the frame is high at the icon
		e.gui.Enabled = age >= 0 and tall > 0
		if e.gui.Enabled then
			local u = math.clamp(age / 0.25, 0, 1)
			local pop = if u < 0.7 then u / 0.7 * 1.2 else 1.2 - (u - 0.7) / 0.3 * 0.2
			local high, wide = w / tall, w / (tall * aspect)
			-- kept inside the frame when there is little headroom
			local x = math.clamp(0.5 + rel.X / (tall * aspect), wide * 0.6, math.max(wide * 0.6, 1 - wide * 0.6))
			local y = math.max(0.5 - rel.Y / tall, high * 0.6 + 0.03)
			e.label.Position = UDim2.fromScale(x, y)
			e.size.Scale = high * pop * view.Y / 100
		end
	end
end

-- a creature's clip at shot time t (0..1): the gait follows the ground covered while walking (pose "run" gallops);
-- a one-shot clip (attack, hit, roar) plays once from the start of the shot, then idles
local function animateCreature(model: Model, s, t: number, still: boolean)
	if s.walking then
		local gait = if s.pose == "run" then "run" else "walk"
		local stride = s.rootH * s.scale * (if gait == "run" then 2.2 else 1.1) -- studs per cycle
		Models.pose(model, gait, (s.walked or 0) / stride * Models.length(model, gait))
		return
	end
	local name, time = s.pose, t * shotSeconds
	local length, loops = Models.length(model, name)
	if not loops then
		if still then
			time = length * 0.4 -- the telling moment of the move
		elseif time > length then
			name, time = "idle", time - length
		end
	end
	Models.pose(model, name, time)
end

-- one shot's character actions: snapshot "from" values at the start, interpolate to the targets at t
local active = {} -- {model, act, from = {...}}

local function beginActs(plan)
	table.clear(active)
	clearIcons()
	for name, act in plan.acts or {} do
		local model = workspace:WaitForChild(name) :: Model
		local s = stateOf(model)
		if act.at then
			local p, yaw, isSeat = spotOf(act.at)
			s.feet = p
			s.seat = if isSeat then { pos = p } else nil
			if yaw then
				s.yaw = yaw
			end
		end
		if act.turn ~= nil then
			s.yaw = s.baseYaw + act.turn
		end
		if act.walk and s.seat then -- getting up to walk: start from where they stand
			s.feet = seatRoot(s) - Vector3.new(0, s.rootH * s.scale, 0)
			s.seat = nil
		end
		local from = { feet = s.feet, yaw = s.yaw, lift = s.lift, scale = s.scale, tint = s.tint }
		local to = {}
		if act.walk then
			local p = spotOf(act.walk.to)
			local keepY = type(act.walk.to) ~= "string" and act.walk.to[2] == nil
			to.feet = Vector3.new(p.X, if keepY then s.feet.Y else p.Y, p.Z)
			local d = to.feet - s.feet
			if Vector3.new(d.X, 0, d.Z).Magnitude > 0.05 then
				to.walkYaw = math.deg(math.atan2(-d.X, -d.Z))
			end
			if act.walk.face ~= nil then
				to.endYaw = act.walk.face
			end
		end
		if act.float then
			to.lift = act.float.h
		end
		if act.scale then
			to.scale = act.scale.s
		end
		if act.tint then
			to.tint = act.tint.amount or 1
			if act.tint.color then
				s.tintColor = Color3.fromRGB(act.tint.color[1], act.tint.color[2], act.tint.color[3])
			end
		end
		table.insert(active, { model = model, act = act, from = from, to = to, fired = false })
		if act.icon and not (plan.hidden or {})[name] then
			makeIcon(model, act.icon)
		end
	end
end

local function lerpAngle(a: number, b: number, k: number): number
	local d = ((b - a + 180) % 360) - 180
	return a + d * k
end

-- apply all character state at shot time t (0..1); clock = seconds for the float bob and fx (nil in stills)
local function stepActs(t: number, clock: number?)
	for _, e in active do
		local s, act, from, to = stateOf(e.model), e.act, e.from, e.to
		if to.feet then
			local k = window(act.walk.during, t)
			s.feet = from.feet:Lerp(to.feet, k)
			local turnIn = math.clamp(k * 6, 0, 1) -- face the way you walk, quickly
			s.yaw = if to.walkYaw then lerpAngle(from.yaw, to.walkYaw, turnIn) else from.yaw
			if to.endYaw and k >= 0.999 then
				s.yaw = s.baseYaw + to.endYaw
			end
			local moving = k > 0.001 and k < 0.999
			if moving then
				local len = (to.feet - from.feet).Magnitude
				if not s.walking then
					local d = act.walk.during or { 0, 1 }
					local span = math.max(((d[2] or 1) - (d[1] or 0)) * shotSeconds, 0.3)
					walkStart(e.model, s, len / span * 1.25) -- eased: the middle runs faster than the average
				end
				s.walked = len * k
				walkStep(e.model, s, len * k / (1.6 * s.scale) * math.pi)
			elseif s.walking then
				walkEnd(e.model, s)
			end
		end
		if to.lift then
			s.lift = from.lift + (to.lift - from.lift) * window(act.float.during, t)
		end
		if to.scale then
			local v = from.scale + (to.scale - from.scale) * window(act.scale.during, t)
			if math.abs(e.model:GetScale() - v) > 1e-4 then
				e.model:ScaleTo(v)
			end
			s.scale = v
		end
		if to.tint then
			s.tint = from.tint + (to.tint - from.tint) * window(act.tint.during, t)
			setTint(e.model, s)
		end
		if act.fx and not e.fired and clock and t >= (act.fx.at or 0) then
			e.fired = true
			burst(e.model, act.fx.kind or "sparkle")
		end
	end
	-- every character that is floating bobs gently, in every shot
	for model, s in states do
		local bob = 0
		if clock and s.lift > 0.05 then
			bob = math.sin(clock * 2.2 + #model.Name) * 0.22 * math.clamp(s.lift / 1.5, 0, 1)
		end
		local legK = math.clamp(s.lift / 1.5, 0, 1)
		if s.r15 and math.abs(legK - s.legK) > 0.01 then
			s.legK = legK
			applyJoints(model, s)
		end
		placeRoot(model, s, bob)
		if s.creature then
			animateCreature(model, s, t, clock == nil)
		end
	end
end

---------------------------------------------------------------------------------------------------------- set lights
-- lights: every Light under the instance is enabled/disabled; parts with a "Glow" colour attribute turn Neon in that
-- colour when on, and dark glass (their "Off" colour attribute, else near-black) when off
local function setLights(path: string, on: boolean)
	local inst = find(path)
	assert(inst, "lights: not found: " .. path)
	local all = inst:GetDescendants()
	table.insert(all, inst)
	for _, d in all do
		if d:IsA("Light") then
			d.Enabled = on
		elseif d:IsA("BasePart") and d:GetAttribute("Glow") then
			d.Material = if on then Enum.Material.Neon else Enum.Material.Glass
			d.Color = if on then d:GetAttribute("Glow") else (d:GetAttribute("Off") or Color3.fromRGB(28, 30, 36))
		end
	end
end

local function applyLights(lights)
	for path, on in lights or {} do
		setLights(path, on)
	end
end

-- hidden: the whole character disappears (parts, decals)
local function setHidden(model: Model, hidden: boolean)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") or d:IsA("Decal") then
			d.LocalTransparencyModifier = if hidden then 1 else 0
		end
	end
end

-- a vfx point -> world position, read every frame so effects follow whoever they belong to:
--   {x, y, z} | "path" | {who = "path", part = "Head", offset = {right, up, forward}}
local function pointOf(v): Vector3
	if type(v) == "table" and v[1] then
		return Vector3.new(v[1], v[2], v[3])
	end
	local path = if type(v) == "string" then v else v.who
	local inst = find(path)
	assert(inst, "vfx point not found: " .. tostring(path))
	local cf: CFrame
	if inst:IsA("Model") then
		local root = (inst:FindFirstChild("HumanoidRootPart") or inst.PrimaryPart) :: BasePart?
		local base = if root then root.CFrame else inst:GetPivot()
		local st = states[inst]
		if type(v) == "table" and v.part == "feet" and st then
			cf = CFrame.new(st.feet + Vector3.new(0, st.lift, 0)) * base.Rotation
		else
			local p = type(v) == "table" and v.part and inst:FindFirstChild(v.part) :: BasePart?
			assert(p or type(v) == "string" or not v.part, path .. " has no part " .. tostring(type(v) == "table" and v.part))
			cf = CFrame.new(if p then (p :: BasePart).Position else base.Position) * base.Rotation
		end
	else
		cf = (inst :: BasePart).CFrame
	end
	local o = type(v) == "table" and v.offset
	if o then
		local f = Vector3.new(cf.LookVector.X, 0, cf.LookVector.Z).Unit
		return cf.Position + f:Cross(Vector3.yAxis) * o[1] + Vector3.new(0, o[2], 0) + f * o[3]
	end
	return cf.Position
end

-- pieces of the set: {home = built pivot, off = current shift}
local pieces = {}
local shifting = {}

local function beginScenery(scenery)
	table.clear(shifting)
	for path, spec in scenery or {} do
		local inst = find(path) :: PVInstance?
		assert(inst, "scenery not found: " .. path)
		local s = pieces[inst]
		if not s then
			s = { home = inst:GetPivot(), off = Vector3.zero }
			pieces[inst] = s
		end
		if spec.hidden ~= nil then
			local all = inst:GetDescendants()
			table.insert(all, inst)
			for _, d in all do
				if d:IsA("BasePart") or d:IsA("Decal") then
					d.LocalTransparencyModifier = if spec.hidden then 1 else 0
				elseif d:IsA("Light") then
					d.Enabled = not spec.hidden
				end
				if d:IsA("BasePart") then -- a see-through part would still throw its shadow
					if d:GetAttribute("SM_Shadow") == nil then
						d:SetAttribute("SM_Shadow", d.CastShadow)
					end
					d.CastShadow = d:GetAttribute("SM_Shadow") and not spec.hidden
				end
			end
		end
		if spec.shift then
			table.insert(shifting, { inst = inst, s = s, from = s.off,
				to = Vector3.new(spec.shift[1], spec.shift[2], spec.shift[3]), during = spec.during })
		end
	end
end

local function stepScenery(t: number)
	for _, e in shifting do
		e.s.off = e.from:Lerp(e.to, window(e.during, t))
		e.inst:PivotTo(e.s.home + e.s.off)
	end
end

local idleStarted = false

function Shot.apply(plan)
	if not idleStarted then -- R15 characters breathe (idle clip) from the first shot, even before a shot names them
		idleStarted = true
		for _, m in workspace:GetChildren() do
			if m:IsA("Model") and string.sub(m.Name, 1, 3) == "SM_" and m:FindFirstChildOfClass("Humanoid") and isR15(m) then
				pose(m, "stand")
			end
		end
	end
	for _, m in workspace:GetChildren() do -- creatures idle from the first shot; a one-shot clip doesn't repeat
		if m:IsA("Model") and m:GetAttribute("SM_Creature") then
			local s = stateOf(m)
			local _, loops = Models.length(m, s.pose)
			if not loops then
				s.pose = "idle"
			end
		end
	end
	for _, c in animators do
		c:Disconnect()
	end
	table.clear(animators)
	if plan.lighting or plan.effects then
		setLook(plan.lighting or curLook, plan.effects)
	end
	for name, expr in plan.faces or {} do
		Faces.apply(workspace:WaitForChild(name) :: Model, expr)
	end
	for name, p in plan.poses or {} do
		pose(workspace:WaitForChild(name) :: Model, p)
	end
	for name, deg in plan.turns or {} do -- old field: same as acts[name].turn
		local s = stateOf(workspace:WaitForChild(name) :: Model)
		s.yaw = s.baseYaw + deg
	end
	for name, h in plan.hidden or {} do
		setHidden(workspace:WaitForChild(name) :: Model, h)
	end
	applyLights(plan.lights)
	beginScenery(plan.scenery)
	beginActs(plan)
	Vfx.begin(plan.vfx, pointOf)
end

-- light cues fired during the move: {{at = 0..1, lights = {path = bool}}}, each once
local function cuesUpTo(plan, t: number, fired: { [number]: boolean })
	for i, cue in plan.light_cues or {} do
		if not fired[i] and t >= (cue.at or 0) then
			fired[i] = true
			applyLights(cue.lights)
		end
	end
end

---------------------------------------------------------------------------------------------------------- camera
-- aim point + facing of a target: a character aims at its head and faces where its root faces; a part at its centre
local function aimOf(target: string, aim: string?): (Vector3, Vector3)
	local inst = find(target)
	assert(inst, "camera target not found: " .. target)
	if inst:IsA("Model") then
		local root = (inst:FindFirstChild("HumanoidRootPart") or inst.PrimaryPart) :: BasePart?
		local head = inst:FindFirstChild("Head") :: BasePart?
		local torso = (inst:FindFirstChild("Torso") or inst:FindFirstChild("UpperTorso") or inst:FindFirstChild("Chest")) :: BasePart?
		local middle = inst:GetPivot().Position -- a prop's pivot is its base: aim half way up
			+ Vector3.new(0, (inst:GetAttribute("SM_Height") or 0) * inst:GetScale() / 2, 0)
		local at = if aim == "torso" and torso then torso.Position elseif head then head.Position else middle
		local look = (if root then root.CFrame else inst:GetPivot()).LookVector
		if math.abs(look.Y) > 0.9 and states[inst] then -- lying down: "in front" is still the way they were facing
			look = forwardOf(states[inst].yaw)
		end
		return at, look
	end
	local p = inst :: BasePart
	return p.Position, p.CFrame.LookVector
end

local function vec(v): Vector3
	return Vector3.new(v[1], v[2], v[3])
end

-- camera CFrame at move progress t (0..1). A character target's facing is read once per shot (frozenLook) so a
-- character turning or walking doesn't swing the camera around; the aim point still follows them.
function Shot.cameraAt(c, t: number, frozenLook: Vector3?): CFrame
	local m = c.move or "push_in"
	local e = ease(t)
	local at: Vector3, from: Vector3
	if c.from then
		from = vec(c.from)
		at = if c.look then vec(c.look) else aimOf(c.target, c.aim)
	else
		local a, look = aimOf(c.target, c.aim)
		look = frozenLook or look
		at = a + Vector3.new(0, c.aim_up or 0, 0)
		local flat = Vector3.new(look.X, 0, look.Z)
		flat = if flat.Magnitude > 1e-3 then flat.Unit else Vector3.new(0, 0, -1)
		local ang = c.angle or 0
		if m == "orbit" then
			ang += (c.amount or 20) * (e - 0.5)
		end
		local dir = CFrame.Angles(0, math.rad(ang), 0):VectorToWorldSpace(flat)
		local dist = c.dist or 6
		from = at + dir * dist + Vector3.new(0, c.height or 0.4, 0)
	end
	local off = from - at
	local dist = off.Magnitude
	local amt = c.amount or 0.22
	local right = off.Unit:Cross(Vector3.yAxis)
	if m == "push_in" then
		from = at + off * (1 - amt * e)
	elseif m == "pull_out" then
		from = at + off * (1 - amt * (1 - e))
	elseif m == "pan_left" or m == "pan_right" then
		local s = (if m == "pan_left" then 1 else -1) * amt * 0.6 * dist * (e - 0.5)
		from += right * s
		at += right * s
	elseif m == "tilt_up" or m == "tilt_down" then
		at += Vector3.new(0, (if m == "tilt_up" then 1 else -1) * amt * 0.7 * dist * (e - 0.5), 0)
	elseif m == "rise" or m == "drop" then
		from += Vector3.new(0, (if m == "rise" then 1 else -1) * amt * dist * (e - 0.5), 0)
	end
	return CFrame.lookAt(from, at), (from - at).Magnitude
end

local function flash(color: Color3, seconds: number)
	local gui = Instance.new("ScreenGui")
	gui.Name = "SM_Marker"
	gui.IgnoreGuiInset = true
	gui.ScreenInsets = Enum.ScreenInsets.None
	gui.DisplayOrder = 1000
	local f = Instance.new("Frame")
	f.Size = UDim2.fromScale(1, 1)
	f.BackgroundColor3 = color
	f.BorderSizePixel = 0
	f.Parent = gui
	gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	task.wait(seconds)
	gui:Destroy()
end

-- lens: fov, optionally zooming to fov_end over the move (a reveal on something far away)
local function fovAt(c, t: number): number
	local f0 = c.fov or 50
	return if c.fov_end then f0 + (c.fov_end - f0) * ease(t) else f0
end

local function frozenLookOf(c): Vector3?
	if c.from or not c.target then
		return nil
	end
	local _, look = aimOf(c.target, c.aim)
	return look
end

-- the framing in use at shot time t: the shot's camera, or the last of its "cuts" reached; u = progress within it
local function framingAt(plan, t: number)
	local cam, from, to, index = plan.camera, 0, 1, 0
	for i, cut in plan.cuts or {} do
		if t >= cut.at then
			cam, from, index = cut.camera, cut.at, i
		else
			to = cut.at
			break
		end
	end
	return cam, math.clamp((t - from) / math.max(to - from, 1e-3), 0, 1), index
end

-- point the camera for shot time t; looks = the facing remembered per framing (read when it starts)
local function frame(plan, t: number, looks): number
	local cam, u, index = framingAt(plan, t)
	if looks[index] == nil then
		looks[index] = frozenLookOf(cam) or false
	end
	camFov = fovAt(cam, u)
	local dist
	camCF, dist = Shot.cameraAt(cam, u, looks[index] or nil)
	focus(dist)
	return dist
end

---------------------------------------------------------------------------------------- screen flash, camera shake
local function flashGui(color): (ScreenGui, Frame)
	local gui = Instance.new("ScreenGui")
	gui.Name = "SM_Flash"
	gui.IgnoreGuiInset = true
	gui.ScreenInsets = Enum.ScreenInsets.None
	gui.DisplayOrder = 900 -- under the cut markers
	gui.ResetOnSpawn = false
	local f = Instance.new("Frame")
	f.Size = UDim2.fromScale(1, 1)
	f.BackgroundColor3 = Color3.fromRGB(color[1], color[2], color[3])
	f.BorderSizePixel = 0
	f.Parent = gui
	gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	return gui, f
end

-- the camera's jolt `age` seconds after the shake starts: a fast wobble in angle (same look near or far), dying out
local function shakeCF(spec, age: number): CFrame
	if age < 0 or age >= spec.seconds then
		return CFrame.identity
	end
	local k = (1 - age / spec.seconds) ^ 2 * spec.strength
	local function n(row: number): number
		return math.clamp(math.noise(age * 19, row, 0.37) * 2.2, -1, 1)
	end
	return CFrame.Angles(math.rad(n(1.5) * 2.2 * k), math.rad(n(7.5) * 1.6 * k), math.rad(n(13.5) * 2 * k))
end

function Shot.still(plan, t: number?)
	local at = t or 0.5
	rate = 1
	Shot.apply(plan)
	stepActs(0, nil)
	cuesUpTo(plan, at, {})
	stepActs(at, nil)
	stepScenery(at)
	Vfx.step(at, shotSeconds, at * shotSeconds + 3)
	task.wait(0.5) -- textures (faces) load, and a new pose's clip settles before the camera aims at the head
	frame(plan, at, {})
	Vfx.step(at, shotSeconds, at * shotSeconds + 3)
	stepIcons(at, nil)
	task.wait(0.2)
	return "ok" -- no flash or shake in a still: they would hide the framing being checked
end

-- a further still of the same shot (another of its cuts), without starting the shot over
function Shot.peek(plan, t: number)
	stepActs(t, nil)
	stepScenery(t)
	frame(plan, t, {})
	Vfx.step(t, shotSeconds, t * shotSeconds + 3)
	stepIcons(t, nil)
	task.wait(0.2)
	return "ok"
end

-- after a still: leave the shot's end state so the next shot's still starts where the video would
function Shot.finish()
	stepActs(1, nil)
	stepScenery(1)
	Vfx.clear()
	return "ok"
end

-- the shot itself; blocks until the end marker is gone
function Shot.run(plan, seconds: number, speed: number?)
	shotSeconds = seconds
	rate = speed or 1
	local function clock(): number -- the shot's own time
		return os.clock() * rate
	end
	Shot.apply(plan)
	stepActs(0, clock())
	stepScenery(0)
	local looks = {}
	frame(plan, 0, looks)
	Vfx.step(0, seconds, 3)
	stepIcons(0, clock())
	task.wait(0.8) -- recording warm-up + texture load
	flash(Color3.fromRGB(255, 0, 255), 0.25)
	local t0 = clock()
	local fired = {}
	local flashed: ScreenGui?, flashFrame: Frame? = nil, nil
	while true do
		local now = clock()
		local t = (now - t0) / seconds
		cuesUpTo(plan, t, fired)
		stepActs(math.min(t, 1), now)
		stepScenery(math.min(t, 1))
		frame(plan, math.min(t, 1), looks)
		Vfx.step(math.min(t, 1), seconds, now - t0 + 3) -- same clock as a still, so it shows what was checked
		if plan.shake then
			camCF *= shakeCF(plan.shake, now - t0 - plan.shake.at * seconds)
		end
		local f = plan.flash
		if f and t >= f.at then
			if not flashed then
				flashed, flashFrame = flashGui(f.color)
			end
			local u = math.clamp((now - t0 - f.at * seconds) / f.seconds, 0, 1)
			flashFrame.BackgroundTransparency = u ^ 1.6
		end
		stepIcons(math.min(t, 1), now)
		if t >= 1 then
			break
		end
		RunService.RenderStepped:Wait()
	end
	if flashed then
		flashed:Destroy()
	end
	flash(Color3.fromRGB(0, 255, 0), 0.3)
	return string.format("%.2f", clock() - t0)
end

return Shot
