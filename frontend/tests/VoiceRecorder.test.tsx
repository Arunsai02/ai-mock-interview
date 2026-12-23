import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// Mock the API module — no real backend / transcription provider in tests.
const mocks = vi.hoisted(() => ({ transcribeAudio: vi.fn() }));

vi.mock("@/lib/api", () => ({
  api: { transcribeAudio: mocks.transcribeAudio },
}));

import VoiceRecorder from "@/components/VoiceRecorder";

// Minimal MediaRecorder stand-in: jsdom has neither it nor getUserMedia.
class FakeMediaRecorder {
  static isTypeSupported = vi.fn(() => true);
  mimeType = "audio/webm";
  ondataavailable: ((event: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;

  constructor(
    public stream: MediaStream,
    public options?: MediaRecorderOptions,
  ) {}

  start = vi.fn();
  stop = vi.fn(() => {
    this.ondataavailable?.({
      data: new Blob(["fake-audio"], { type: "audio/webm" }),
    });
    this.onstop?.();
  });
}

function mockMic(allowed = true) {
  const track = { stop: vi.fn() };
  const getUserMedia = allowed
    ? vi.fn().mockResolvedValue({ getTracks: () => [track] })
    : vi.fn().mockRejectedValue(new Error("NotAllowedError"));
  Object.defineProperty(navigator, "mediaDevices", {
    value: { getUserMedia },
    configurable: true,
  });
  return { getUserMedia, track };
}

describe("VoiceRecorder", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.stubGlobal("MediaRecorder", FakeMediaRecorder);
    URL.createObjectURL = vi.fn(() => "blob:fake-recording");
    URL.revokeObjectURL = vi.fn();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders the record button and typing hint", () => {
    mockMic();
    render(<VoiceRecorder onTranscript={vi.fn()} />);
    expect(
      screen.getByRole("button", { name: /record voice answer/i }),
    ).toBeInTheDocument();
    expect(screen.getByText(/or just type/i)).toBeInTheDocument();
  });

  it("shows a clear error when microphone permission is denied", async () => {
    mockMic(false);
    const onTranscript = vi.fn();
    const user = userEvent.setup();
    render(<VoiceRecorder onTranscript={onTranscript} />);

    await user.click(
      screen.getByRole("button", { name: /record voice answer/i }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /microphone permission was denied/i,
    );
    expect(onTranscript).not.toHaveBeenCalled();
  });

  it("records, transcribes on stop and passes the transcript up", async () => {
    const { track } = mockMic();
    mocks.transcribeAudio.mockResolvedValue({
      text: "HashMap uses buckets and equals.",
    });
    const onTranscript = vi.fn();
    const user = userEvent.setup();
    render(<VoiceRecorder onTranscript={onTranscript} />);

    await user.click(
      screen.getByRole("button", { name: /record voice answer/i }),
    );
    expect(
      await screen.findByRole("button", { name: /stop recording/i }),
    ).toBeInTheDocument();
    expect(screen.getByText(/recording 0:00/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /stop recording/i }));

    expect(onTranscript).toHaveBeenCalledWith(
      "HashMap uses buckets and equals.",
      expect.objectContaining({ durationSeconds: expect.any(Number) }),
    );
    expect(mocks.transcribeAudio).toHaveBeenCalledTimes(1);
    const blob = mocks.transcribeAudio.mock.calls[0][0] as Blob;
    expect(blob.type).toBe("audio/webm");
    expect(track.stop).toHaveBeenCalled(); // mic released after recording
    // Playback of the recording is offered.
    expect(screen.getByLabelText(/your recording/i)).toBeInTheDocument();
  });

  it("shows the backend error (e.g. mock-mode 503) and offers retry", async () => {
    mockMic();
    mocks.transcribeAudio.mockRejectedValue(
      new Error(
        "Voice transcription needs an API key. Typing your answer still works.",
      ),
    );
    const onTranscript = vi.fn();
    const user = userEvent.setup();
    render(<VoiceRecorder onTranscript={onTranscript} />);

    await user.click(
      screen.getByRole("button", { name: /record voice answer/i }),
    );
    await user.click(
      await screen.findByRole("button", { name: /stop recording/i }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /needs an API key/i,
    );
    expect(onTranscript).not.toHaveBeenCalled();
    expect(
      screen.getByRole("button", { name: /retry transcription/i }),
    ).toBeInTheDocument();
  });
});
