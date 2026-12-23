--[[
    dan_overlay_gameplay.lua — Zero-Lag Gameplay Bridge for ScreenGameplay.
    Writes when the screen opens, once when the song starts to sound, and when it ends.
    Performs 0 disk writes and 0 CPU work while notes are actively falling: the song
    starts in the lead-in, and then the watch for it is removed.
--]]

local PRIMARY_FILE = "Save/DanOverlayGameplay.txt"
local COMPAT_FILE = "Save/DanielGameplay.txt"
local EVAL_FILE = "Save/DanOverlayEval.txt"

local function getRate()
    local ok, value = pcall(function()
        if getCurRateValue then return getCurRateValue() end
        if getCurRate then return getCurRate() end
        return 1.0
    end)
    if ok and type(value) == "number" and value > 0 then
        return value
    end
    return 1.0
end

local function musicSeconds()
    local ok, value = pcall(function()
        return GAMESTATE:GetCurMusicSeconds()
    end)
    if ok and type(value) == "number" then
        return value
    end
    return nil
end

-- started: the song is sounding, so music_seconds is its real position now.
-- DanOverlay counts from it by the clock (the file's own time says when)
local function writeGameplayState(playing, started)
    local seconds = musicSeconds() or 0.0

    local rate = getRate()

    local output =
        "playing=" .. (playing and "1" or "0") .. "\n" ..
        "started=" .. (started and "1" or "0") .. "\n" ..
        "music_seconds=" .. tostring(seconds) .. "\n" ..
        "rate=" .. tostring(rate) .. "\n"

    pcall(function()
        File.Write(PRIMARY_FILE, output)
        File.Write(COMPAT_FILE, output)
        if playing and not started then
            -- Invalidate stale evaluation file on new play session start
            File.Write(EVAL_FILE, "state=2\n")
        end
    end)
end

return Def.ActorFrame {
    BeginCommand = function(self)
        -- The screen opens: the position is still the one of the menu's preview
        writeGameplayState(true, false)

        -- The song starts: its position moves forward steadily for a moment
        local last, running, done = nil, 0, false
        self:SetUpdateFunction(function(actor)
            if done then return end
            local now = musicSeconds()
            if now and last and now >= last and now - last < 0.25 then
                running = running + (now - last)
            else
                running = 0
            end
            last = now
            if running >= 0.3 then
                done = true
                writeGameplayState(true, true)
                actor:SetUpdateFunction(nil)
            end
        end)
    end,

    -- Write once when gameplay ends: at the end of the song, or left with Esc
    OffCommand = function(self) writeGameplayState(false, false) end,
    CancelCommand = function(self) writeGameplayState(false, false) end
}
