class VoiceServiceError(RuntimeError):
    pass


class VoiceUpstreamError(VoiceServiceError):
    pass
