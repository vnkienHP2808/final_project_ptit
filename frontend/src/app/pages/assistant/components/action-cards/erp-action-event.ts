/** Fired on window after a confirmed assistant action changed the ERP (applied or undone); pages that show that data
 * listen and load it again. detail: { kind, id } of the card. */
export const ERP_ACTION_EVENT = 'erp-action-applied'

export interface ErpActionDetail {
  kind: string
  id: string
}
