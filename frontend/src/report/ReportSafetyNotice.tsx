import type { RefObject } from 'react'

export function ReportSafetyNotice({ dialogRef, onContinue }: {
  dialogRef: RefObject<HTMLDialogElement | null>; onContinue: () => void
}) {
  return <dialog className="rf-safety-notice" ref={dialogRef} aria-labelledby="report-safety-notice-title" aria-describedby="report-safety-notice-example">
    <h2 id="report-safety-notice-title">위험이 있을 경우 상급자에게 먼저 보고하세요</h2>
    <p id="report-safety-notice-example">예를 들어 압력이 선박에서 정한 기준보다 크게 떨어지거나 냉각수 온도가 급상승한 경우입니다.</p>
    <div className="rf-safety-notice-actions">
      <button className="button button--secondary" type="button" onClick={() => dialogRef.current?.close()}>돌아가기</button>
      <button className="button button--primary" type="button" onClick={() => {
        dialogRef.current?.close()
        onContinue()
      }}>보고 작성 계속</button>
    </div>
  </dialog>
}
