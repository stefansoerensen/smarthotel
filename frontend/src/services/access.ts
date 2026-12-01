import type { AccessKeyPage } from "../types";
import { api } from "./api";

export async function listAccessKeys(propertyCode: string, includeRevoked = false): Promise<AccessKeyPage> {
  const url = `/properties/${encodeURIComponent(propertyCode)}/access-keys`;
  return (await api.get<AccessKeyPage>(url, { params: includeRevoked ? { include_revoked: true } : {} })).data;
}
