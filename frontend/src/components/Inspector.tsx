import { Activity, BookOpen } from 'lucide-react'
import type { Trace, Source } from '@/lib/api'

export function Sources({items}:{items:Source[]}){
  return items.length>0&&<div className="sources"><strong><BookOpen size={15}/>Источники RAG</strong>
    {items.map((s,i)=><div key={i}>{s.source} · {s.heading} <small>score {s.score}</small></div>)}
  </div>
}

export function Inspector({trace:t}:{trace:Trace}){
  return <details className="inspector">
    <summary><Activity size={16}/> Agent Inspector <span>{t.duration_ms} мс · {t.total_tokens} токенов</span></summary>
    <div className="diagnostics">
      <code>run_id · {t.run_id}</code>
      <div>{t.doc_mode} · завершение <b>{t.finish_reason}</b></div>
      <div>LLM × {t.llm_calls} · инструменты × {t.tool_calls} · вход {t.prompt_tokens} · выход {t.completion_tokens}</div>
      {t.errors.length>0&&<div className="problem">Ошибки · {t.errors.join(', ')}</div>}
      {!t.tools.length&&<p>Инструменты не вызывались</p>}
      {t.tools.map((tool,i)=><div className="tool" key={i}>
        <strong>{i+1}. {tool.name}</strong>
        <pre>Аргументы {JSON.stringify(tool.arguments)}{'\n'}Результат {JSON.stringify(tool.result,null,2)}</pre>
      </div>)}
      <Sources items={t.tools.flatMap(tool=>tool.result.sources??[])}/>
    </div>
  </details>
}
