"use client";
import { useQuery } from "@tanstack/react-query";
import { get } from "./api";
import type { Instrument, User } from "./types";

export const useMe = () => useQuery({ queryKey: ["me"], queryFn: () => get<User>("/auth/me"), staleTime: 5 * 60_000 });
export const useInstruments = () => useQuery({ queryKey: ["instruments"], queryFn: () => get<Instrument[]>("/instruments") });
