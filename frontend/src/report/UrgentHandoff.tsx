import type { HandoffLine } from './model'

export function UrgentHandoff({ lines }: { lines: HandoffLine[] }) {
  return <section className="rf-handoff" aria-label="책임자에게 전달할 메모">
    <h2>책임자에게 전달할 메모</h2>
    <p>화면을 보며 알고 있는 내용부터 전달하세요. 입력을 마칠 때까지 기다릴 필요는 없습니다.</p>
    {lines.length > 0 && <dl className="rf-read-fields">{lines.map(line => <div key={line.label + line.text}>
      <dt>{line.label}</dt><dd className="rf-preserve">{line.text}</dd>
    </div>)}</dl>}
    <p className="rf-hint">언제·어디에서 무엇을 봤는지, 이미 한 조치가 있는지 알려주세요. 모르는 내용은 미확인으로 전달할 수 있습니다.</p>
  </section>
}
