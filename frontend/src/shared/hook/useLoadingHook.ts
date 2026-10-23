import { useContext } from 'react'
import { LoadingContext } from '@/shared/context/LoadingContext'

const useLoadingHook = () => {
  const ctx = useContext(LoadingContext)
  if (!ctx) throw new Error('useLoadingHook phải được dùng bên trong <LoadingProvider>')
  return ctx
}

export default useLoadingHook
