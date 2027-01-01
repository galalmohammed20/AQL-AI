import {useEffect,useState} from 'react'
import {getSystemStatus,type SystemStatus} from '../../api/system'

export function useSystemStatus(apiKey:string){
  const [status,setStatus]=useState<SystemStatus|null>(null)
  const [checkedKey,setCheckedKey]=useState('')
  const [revision,setRevision]=useState(0)
  const [loading,setLoading]=useState(false)
  const [failed,setFailed]=useState(false)
  useEffect(()=>{
    setStatus(null);setCheckedKey('');setFailed(false)
    if(!apiKey){setLoading(false);return}
    const controller=new AbortController()
    setLoading(true)
    void getSystemStatus(apiKey,AbortSignal.any([controller.signal,AbortSignal.timeout(10000)]))
      .then(value=>{if(!controller.signal.aborted){setStatus(value);setCheckedKey(apiKey)}})
      .catch(()=>{if(!controller.signal.aborted)setFailed(true)})
      .finally(()=>{if(!controller.signal.aborted)setLoading(false)})
    return ()=>controller.abort()
  },[apiKey,revision])
  return {status:checkedKey===apiKey?status:null,loading,failed,refresh:()=>setRevision(v=>v+1)}
}
