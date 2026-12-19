import './reader.css'

// message is resolved by the parent: a child calling useMe() would restart the failed /api/me query
export function ScreenError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <section className="screen screen-error" role="alert">
      <p>{message || 'Something went wrong'}</p>
      <button className="screen-error__btn tap" onClick={onRetry}>
        ↻
      </button>
    </section>
  )
}
