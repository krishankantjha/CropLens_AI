import { Activity } from "lucide-react";
import { LoadingSkeleton } from "@/features/home/LoadingSkeleton";
import { useLanguage } from "@/contexts/LanguageContext";
import { money } from "@/lib/format";
import type { ResidualDetectorStatus, ResidualDriftResponse } from "@/types/api";
import type { ReactNode } from "react";

type ResidualDriftCardProps = {
  isAuthenticated: boolean;
  loading: boolean;
  errorPanel: ReactNode;
  report: ResidualDriftResponse | null;
};

function detectorLabel(detector: ResidualDetectorStatus["detector"], t: (key: "residualDriftPageHinkley" | "residualDriftAdwin" | "residualDriftRolling") => string): string {
  if (detector === "page_hinkley") return t("residualDriftPageHinkley");
  if (detector === "adwin") return t("residualDriftAdwin");
  return t("residualDriftRolling");
}

function statusLabel(status: string, t: ReturnType<typeof useLanguage>["t"]): string {
  if (status === "alarm") return t("residualDriftShifted");
  if (status === "reestimating_reference") return t("residualDriftUpdating");
  if (status === "insufficient_history" || status === "not_yet_monitored") return t("residualDriftNeedHistory");
  return t("residualDriftSteady");
}

export function ResidualDriftCard({ isAuthenticated, loading, errorPanel, report }: ResidualDriftCardProps) {
  const { t } = useLanguage();
  if (!isAuthenticated) return null;

  if (loading) {
    return (
      <article className="support-card support-card--drift" id="residual-drift">
        <div className="support-icon">
          <Activity size={20} />
        </div>
        <div>
          <span className="card-kicker">{t("residualDriftChecking")}</span>
          <LoadingSkeleton label={t("residualDriftReviewing")} />
        </div>
      </article>
    );
  }

  if (errorPanel) {
    return (
      <article className="support-card support-card--drift" id="residual-drift">
        <div className="support-icon">
          <Activity size={20} />
        </div>
        <div>{errorPanel}</div>
      </article>
    );
  }

  if (!report) return null;

  const shifted = report.detectors.some((detector) => detector.alarm_active);
  const needsHistory = report.detectors.every(
    (detector) => detector.status === "insufficient_history" || detector.status === "not_yet_monitored",
  );
  const latest = report.detectors.find((detector) => typeof detector.latest_abs_error === "number")?.latest_abs_error;
  const gateStatus = report.gate?.status ?? "unavailable";
  const updated = Boolean(report.adaptation?.price_guess_updated);
  const toneClass = gateStatus === "abstain"
    ? " residual-drift--hold"
    : gateStatus === "caution"
      ? " residual-drift--careful"
      : shifted
        ? " residual-drift--shift"
        : "";
  const gateMessage = gateStatus === "abstain"
    ? (updated ? t("residualGateHoldUpdated") : t("residualGateHold"))
    : gateStatus === "caution"
      ? (updated ? t("residualGateCarefulUpdated") : t("residualGateCareful"))
      : gateStatus === "normal"
        ? t("residualGateUse")
        : t("residualGateWait");
  const title = needsHistory
    ? t("residualDriftNeedHistory")
    : gateStatus === "abstain" || gateStatus === "caution"
      ? gateMessage
      : shifted
        ? t("residualDriftShiftTitle")
        : t("residualDriftClearTitle");
  const detail = needsHistory
    ? t("residualDriftShortHistory")
    : (gateStatus === "abstain" || gateStatus === "caution") && updated
      ? t("residualDriftOriginal")
      : shifted
        ? t("residualDriftShiftDetail")
        : t("residualDriftClearDetail");

  return (
    <article className={`support-card support-card--drift${toneClass}`} id="residual-drift">
      <div className="support-icon">
        <Activity size={20} />
      </div>
      <div className="risk-workspace__content">
        <span className="card-kicker">{t("residualDriftKicker")}</span>
        <h3>{title}</h3>
        <p className="risk-workspace__message">{detail}</p>
        <ul className="drift-list">
          {report.detectors.map((detector) => (
            <li key={detector.detector}>
              <span>{detectorLabel(detector.detector, t)}</span>
              <strong>{statusLabel(detector.status, t)}</strong>
            </li>
          ))}
        </ul>
        <p className="drift-meta">
          {t("residualDriftReference")}: {money(report.calibration_mean_abs_error ?? undefined)}
          {" · "}
          {t("residualDriftLatest")}: {money(latest ?? undefined)}
        </p>
        <div className="drift-actions">
          <h4>{t("residualAdaptHeading")}</h4>
          <p className="risk-workspace__message">{updated ? t("residualAdaptUpdated") : t("residualAdaptSame")}</p>
          {updated ? (
            <p className="drift-meta">
              {t("residualAdaptCount")}: {report.adaptation.refit_count}
              {" · "}
              {t("residualAdaptLast")}: {report.adaptation.last_refit_date}
            </p>
          ) : null}
          <h4>{t("residualGateHeading")}</h4>
          <p className="risk-workspace__message">{gateMessage}</p>
        </div>
        <p className="drift-meta">{t("residualDriftNote")}</p>
      </div>
    </article>
  );
}
