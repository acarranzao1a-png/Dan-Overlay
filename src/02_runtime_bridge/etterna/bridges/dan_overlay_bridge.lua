local PRIMARY_FILE = "Save/DanOverlayBridge.txt"
local COMPAT_FILE = "Save/DanielBridge.txt"

local lastChartKey = ""
local lastRateVal = 1.0

local function writeBridgeState(song, steps)
    if song == nil then
        return
    end

    if steps == nil then
        steps = GAMESTATE:GetCurrentSteps()
    end

    local title = song:GetDisplayMainTitle() or ""
    local artist = song:GetDisplayArtist() or ""
    local song_dir = song:GetSongDir() or ""

    local difficulty = ""
    local meter = ""
    local stepstype = ""
    local description = ""
    local step_file = ""

    if steps ~= nil then
        difficulty = tostring(steps:GetDifficulty() or "")
        meter = tostring(steps:GetMeter() or "")
        stepstype = tostring(steps:GetStepsType() or "")
        description = steps:GetDescription() or ""
        step_file = steps:GetFilename() or ""
    end

    local rate = 1.0
    local ok_rate, rate_val = pcall(function()
        if getCurRateValue then return getCurRateValue() end
        if getCurRate then return getCurRate() end
        return 1.0
    end)
    if ok_rate and type(rate_val) == "number" and rate_val > 0 then
        rate = rate_val
    end

    local msd_overall = 0
    local msd_stream = 0
    local msd_jumpstream = 0
    local msd_handstream = 0
    local msd_stamina = 0
    local msd_jackspeed = 0
    local msd_chordjack = 0
    local msd_technical = 0

    if steps ~= nil then
        local function safeMSD(index)
            local ok, value = pcall(function()
                return steps:GetMSD(rate, index)
            end)
            if ok and type(value) == "number" then
                return value
            end
            return 0
        end

        msd_overall = safeMSD(1)
        msd_stream = safeMSD(2)
        msd_jumpstream = safeMSD(3)
        msd_handstream = safeMSD(4)
        msd_stamina = safeMSD(5)
        msd_jackspeed = safeMSD(6)
        msd_chordjack = safeMSD(7)
        msd_technical = safeMSD(8)
    end

    local output =
        "bridge_version=5\n" ..
        "game=etterna\n" ..
        "title=" .. title .. "\n" ..
        "artist=" .. artist .. "\n" ..
        "song_dir=" .. song_dir .. "\n" ..
        "step_file=" .. step_file .. "\n" ..
        "description=" .. description .. "\n" ..
        "difficulty=" .. difficulty .. "\n" ..
        "meter=" .. meter .. "\n" ..
        "stepstype=" .. stepstype .. "\n" ..
        "rate=" .. tostring(rate) .. "\n" ..
        "msd_overall=" .. tostring(msd_overall) .. "\n" ..
        "msd_stream=" .. tostring(msd_stream) .. "\n" ..
        "msd_jumpstream=" .. tostring(msd_jumpstream) .. "\n" ..
        "msd_handstream=" .. tostring(msd_handstream) .. "\n" ..
        "msd_stamina=" .. tostring(msd_stamina) .. "\n" ..
        "msd_jackspeed=" .. tostring(msd_jackspeed) .. "\n" ..
        "msd_chordjack=" .. tostring(msd_chordjack) .. "\n" ..
        "msd_technical=" .. tostring(msd_technical) .. "\n"

    pcall(function()
        File.Write(PRIMARY_FILE, output)
        File.Write(COMPAT_FILE, output)
    end)
end

local function checkAndUpdate()
    local song = GAMESTATE:GetCurrentSong()
    local steps = GAMESTATE:GetCurrentSteps()
    if not song then return end

    local songDir = song:GetSongDir() or ""
    local stepFile = steps and (steps:GetFilename() or "") or ""

    -- If steps belong to a different song during rapid wheel scrolling, fetch matching steps from current song
    if songDir ~= "" and (stepFile == "" or not string.find(stepFile, songDir, 1, true)) then
        local allSteps = song:GetAllSteps()
        if allSteps and #allSteps > 0 then
            local curDiff = steps and steps:GetDifficulty()
            local matched = false
            for _, s in ipairs(allSteps) do
                if curDiff and s:GetDifficulty() == curDiff then
                    steps = s
                    stepFile = s:GetFilename() or ""
                    matched = true
                    break
                end
            end
            if not matched then
                steps = allSteps[1]
                stepFile = steps:GetFilename() or ""
            end
        end
    end

    if not steps then return end

    local chartKey = (song:GetDisplayMainTitle() or "") .. "::" .. stepFile .. "::" .. tostring(steps:GetDifficulty() or "") .. "::" .. tostring(steps:GetMeter() or "") .. "::" .. (steps:GetDescription() or "") .. "::" .. tostring(steps:GetStepsType() or "")
    local rate = 1.0
    pcall(function()
        if getCurRateValue then rate = getCurRateValue() end
    end)

    if chartKey ~= lastChartKey or rate ~= lastRateVal then
        lastChartKey = chartKey
        lastRateVal = rate
        writeBridgeState(song, steps)
    end
end

-- ── Where the preview of the selected song is ──────────────────────────────
-- The sample of the menu, or the whole chart in the theme's chart preview.
-- DanOverlay counts by the clock from the last position written here (the file's
-- own time says when), so this writes only when that stops being true: the music
-- starts, loops, is moved by hand, is paused, changes its speed or stops.
local MENU_FILE = "Save/DanOverlayMenu.txt"
local JUMP_S = 0.06          -- this far from where it should be, it was moved...
local JUMP_FRAMES = 3        -- ...unless it was only a slow frame of the game
local DRIFT_S = 0.012        -- a slow difference between the two clocks
local START_WAIT_S = 2.0     -- the longest a song is waited for
local WRITE_GAP_S = 0.05

local heard = nil            -- what the game was asked to play: { dir, file, waiting, asked }
local said = nil             -- what the file says: { on, paused, pos, at, rate }
local lastPos, lastAt = nil, nil
local drift, away = 0, 0
local leaving = false

local function sayPreview(on, paused, pos, at, rate)
    if said and at - said.at < WRITE_GAP_S and on and said.on then return end  -- the next frame
    said = { on = on, paused = paused, pos = pos, at = at, rate = rate }
    drift, away = 0, 0
    pcall(function()
        File.Write(MENU_FILE,
            "sounding=" .. (on and "1" or "0") .. "\n" ..
            "paused=" .. (paused and "1" or "0") .. "\n" ..
            "music_seconds=" .. tostring(pos) .. "\n" ..
            "rate=" .. tostring(rate) .. "\n" ..
            "song_dir=" .. (on and heard.dir or "") .. "\n" ..
            "file=" .. (on and heard.file or "") .. "\n")
    end)
end

-- The game was asked to play the selected song: it has to load it first
local function previewAsked()
    local song, steps = GAMESTATE:GetCurrentSong(), GAMESTATE:GetCurrentSteps()
    if not song then heard = nil return end
    local file = ""
    pcall(function() file = (steps or song):GetPreviewMusicPath() or "" end)
    heard = { dir = song:GetSongDir() or "", file = file, waiting = true, asked = GetTimeSinceStart() }
end

local function followPreview()
    if leaving then return end
    local top = SCREENMAN:GetTopScreen()
    if not top or not top.GetSampleMusicPosition then return end
    local at, pos, rate = GetTimeSinceStart(), top:GetSampleMusicPosition(), lastRateVal
    local step, dt = pos - (lastPos or pos), at - (lastAt or at)
    lastPos, lastAt = pos, at

    -- A folder of the wheel, or another song: that music is not this one's
    local song = GAMESTATE:GetCurrentSong()
    if heard and (not song or song:GetSongDir() ~= heard.dir) then heard = nil end
    -- Until it sounds the game counts on from the music before, then jumps
    if heard and heard.waiting and (step < -0.02 or step > dt * 2 + 0.5 or at - heard.asked > START_WAIT_S) then
        heard.waiting = false
    end
    if not heard or heard.waiting then
        if said and said.on then sayPreview(false, false, pos, at, rate) end
        return
    end

    local paused = top.IsSampleMusicPaused and top:IsSampleMusicPaused() or false
    if not said.on or said.paused ~= paused or said.rate ~= rate then
        sayPreview(true, paused, pos, at, rate)
        return
    end
    local off = pos - (said.pos + (paused and 0 or (at - said.at) * rate))
    away = math.abs(off) > JUMP_S and away + 1 or 0
    if away >= JUMP_FRAMES then
        sayPreview(true, paused, pos, at, rate)
    elseif away == 0 and not paused then
        -- a slow frame reads a late position: one alone hardly counts
        local e = math.max(-0.01, math.min(0.01, off - drift))
        drift = drift + e * math.min(dt, 0.017) * 4
        if math.abs(drift) > DRIFT_S and at - said.at > 0.5 then
            sayPreview(true, paused, pos - off + drift, at, rate)
        end
    end
end

local function leave()
    if leaving then return end
    sayPreview(false, false, 0, GetTimeSinceStart(), lastRateVal)
    leaving = true
end

return Def.ActorFrame {
    BeginCommand = function(self)
        checkAndUpdate()
        -- also says that no play is going on, however the last one ended
        sayPreview(false, false, 0, GetTimeSinceStart(), lastRateVal)
        local elapsed = 0
        self:SetUpdateFunction(function(actor, delta)
            followPreview()
            elapsed = elapsed + delta
            if elapsed >= 0.08 then
                elapsed = 0
                checkAndUpdate()
            end
        end)
    end,

    PlayingSampleMusicMessageCommand = function(self) previewAsked() end,
    OffCommand = function(self) leave() end,
    CancelCommand = function(self) leave() end,

    CurrentSongChangedMessageCommand = function(self) checkAndUpdate() end,
    CurrentStepsChangedMessageCommand = function(self) checkAndUpdate() end,
    DelayedChartUpdateMessageCommand = function(self) checkAndUpdate() end,
    WheelSettledMessageCommand = function(self) checkAndUpdate() end,
    ChangedStepsMessageCommand = function(self) checkAndUpdate() end,
    CurrentRateChangedMessageCommand = function(self) checkAndUpdate() end,
    SortOrderChangedMessageCommand = function(self) checkAndUpdate() end,
    TabChangedMessageCommand = function(self) checkAndUpdate() end,
}
