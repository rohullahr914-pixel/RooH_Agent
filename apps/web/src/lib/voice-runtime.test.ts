import { describe, expect, it } from "vitest";
import { AdaptiveAudioBuffer, AdaptiveVoiceActivityGate, applyMicrophoneMute, backoffMs, pcmRms, schedulePCMChunk, stateTransition, VoiceActivityGate, websocketHighWaterMark } from "./voice-runtime";

describe("voice runtime guardrails", () => {
  it("keeps interruption transitions deterministic", () => {
    expect(stateTransition("speaking", "interrupted")).toBe("interrupted");
    expect(stateTransition("interrupted", "listening")).toBe("listening");
    expect(stateTransition("processing", "speaking")).toBe("speaking");
    expect(stateTransition("idle", "error")).toBe("error");
  });

  it("uses bounded exponential backoff with jitter", () => {
    expect(backoffMs(0)).toBeGreaterThanOrEqual(900);
    expect(backoffMs(0)).toBeLessThanOrEqual(1800);
    expect(backoffMs(3)).toBeGreaterThanOrEqual(6000);
    expect(backoffMs(3)).toBeLessThanOrEqual(12000);
  });

  it("suppresses silence while retaining periodic keep-alive audio", () => {
    const gate = new VoiceActivityGate(0.02, 0.01, 2, 3, 4);
    expect(gate.next(0).send).toBe(false);
    expect(gate.next(0).send).toBe(false);
    expect(gate.next(0).send).toBe(false);
    expect(gate.next(0).send).toBe(true);
  });

  it("uses hysteresis and a hangover around speech", () => {
    const gate = new VoiceActivityGate(0.02, 0.01, 2, 2, 20);
    expect(gate.next(0.03).speechStarted).toBe(false);
    expect(gate.next(0.03).speechStarted).toBe(true);
    expect(gate.next(0).speechEnded).toBe(false);
    expect(gate.next(0).speechEnded).toBe(true);
  });

  it("does not treat faint background noise as speech", () => {
    const gate = new AdaptiveVoiceActivityGate();
    for (let frame = 0; frame < 20; frame += 1) {
      expect(gate.next(0.009).speechStarted).toBe(false);
    }
    for (let frame = 0; frame < 5; frame += 1) {
      expect(gate.next(0.03).speechStarted).toBe(false);
    }
    expect(gate.next(0.03).speechStarted).toBe(true);
  });

  it("keeps enough playback lead for a jittery VPN route", () => {
    expect(new AdaptiveAudioBuffer().lead()).toBeCloseTo(0.32);
  });

  it("measures input energy and lowers buffering on weak networks", () => {
    expect(pcmRms(new Float32Array([1, -1]))).toBe(1);
    expect(websocketHighWaterMark("2g")).toBeLessThan(websocketHighWaterMark("4g"));
  });

  it("buffers the first PCM chunk and schedules following chunks without gaps", () => {
    const first = schedulePCMChunk(10, 0, 0.2);
    expect(first.startAt).toBeCloseTo(10.32);
    const second = schedulePCMChunk(10.05, first.queuedUntil, 0.2);
    expect(second.startAt).toBeCloseTo(first.queuedUntil);
    expect(second.queuedUntil).toBeCloseTo(10.72);
  });

  it("rebuilds playback lead after an underrun", () => {
    const next = schedulePCMChunk(20, 19.5, 0.1);
    expect(next.startAt).toBeCloseTo(20.32);
  });
});


describe("voice recovery and microphone privacy", () => {
  it.each(["processing", "reconnecting", "speaking", "interrupted", "connecting"] as const)("returns from %s to listening after completion", state => {
    expect(stateTransition(state, "listening")).toBe("listening");
  });
  it("can explicitly retry after an error without accepting late playback", () => {
    expect(stateTransition("error", "speaking")).toBe("error");
    expect(stateTransition("error", "connecting")).toBe("connecting");
    expect(stateTransition("disconnected", "speaking")).toBe("disconnected");
  });
  it("keeps replacement microphone tracks muted on reconnect", () => {
    const original = {enabled:true}, replacement = {enabled:true};
    applyMicrophoneMute({getAudioTracks:()=>[original as MediaStreamTrack]}, true);
    applyMicrophoneMute({getAudioTracks:()=>[replacement as MediaStreamTrack]}, true);
    expect(original.enabled).toBe(false);
    expect(replacement.enabled).toBe(false);
    applyMicrophoneMute({getAudioTracks:()=>[replacement as MediaStreamTrack]}, false);
    expect(replacement.enabled).toBe(true);
  });
});
