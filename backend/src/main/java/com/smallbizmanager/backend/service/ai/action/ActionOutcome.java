package com.smallbizmanager.backend.service.ai.action;

public record ActionOutcome(Result result, String detail) {

    public enum Result { DONE, STALE, FAILED }

    public static ActionOutcome done() {
        return new ActionOutcome(Result.DONE, null);
    }

    public static ActionOutcome stale(String detail) {
        return new ActionOutcome(Result.STALE, detail);
    }

    public static ActionOutcome failed(String detail) {
        return new ActionOutcome(Result.FAILED, detail);
    }
}
