/**
 * Tests de `apiErrorOf` : la normalisation des erreurs du back-end en message
 * lisible. C'est le contrat front↔back (`{ detail, code }`) — chaque cas
 * couvre une forme de réponse distincte du back-end :
 * - erreur d'API standard (4xx `{ detail, code }`) ;
 * - validation Pydantic (422, `detail` est un tableau) ;
 * - erreur non reconnue (fallback générique).
 */

import { describe, expect, it } from 'vitest'
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import { apiErrorOf } from './http'

/**
 * `InternalAxiosRequestConfig` (l'argument interne d'`AxiosError`) exige `headers`
 * non nul, là où le config public `AxiosRequestConfig` le rend optionnel. On garde
 * le config au type public et on le rétrograde : `apiErrorOf` n'y lit que
 * `response?.data`.
 */
function internalConfig(): InternalAxiosRequestConfig {
  return { headers: {} } as unknown as InternalAxiosRequestConfig
}

/** Construit une réponse HTTP que le back-end renverrait, sous forme `AxiosResponse`. */
function axiosResponse(responseData: unknown, status = 400): AxiosResponse {
  return {
    data: responseData,
    status,
    statusText: 'Error',
    headers: {} as AxiosResponse['headers'],
    config: internalConfig(),
  }
}

/** Construit une AxiosError portant la réponse HTTP que le back-end renverrait. */
function axiosError(responseData: unknown, status = 400): AxiosError {
  return new AxiosError('Request failed', undefined, internalConfig(), undefined, axiosResponse(responseData, status))
}

describe('apiErrorOf', () => {
  it('expose le detail et le code d"une erreur d"API standard', () => {
    const err = axiosError({ detail: 'Identifiants invalides.', code: 'UNAUTHORIZED' }, 401)
    expect(apiErrorOf(err)).toEqual({ detail: 'Identifiants invalides.', code: 'UNAUTHORIZED' })
  })

  it('expose le detail d"une erreur sans code', () => {
    const err = axiosError({ detail: 'E-mail déjà utilisé.' }, 409)
    expect(apiErrorOf(err)).toEqual({ detail: 'E-mail déjà utilisé.' })
  })

  it('prend le premier message d"une erreur de validation (422)', () => {
    const err = axiosError(
      {
        detail: [
          { msg: "Champ 'name' requis", loc: ['body', 'name'] },
          { msg: "Champ 'quantity' doit être positif", loc: ['body', 'quantity'] },
        ],
      },
      422,
    )
    expect(apiErrorOf(err).detail).toBe("Champ 'name' requis")
  })

  it('restitue le fallback générique quand la réponse est inconnue', () => {
    const err = axiosError({})
    expect(apiErrorOf(err)).toEqual({ detail: 'Une erreur est survenue.' })
  })

  it('restitue le fallback générique pour une erreur sans réponse (réseau)', () => {
    const err = new AxiosError('Network Error', undefined, internalConfig(), undefined, undefined)
    expect(apiErrorOf(err)).toEqual({ detail: 'Une erreur est survenue.' })
  })
})
