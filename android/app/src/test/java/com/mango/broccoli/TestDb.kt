package com.mango.broccoli

import java.io.File
import java.sql.DriverManager

/** 컴퓨터용 SQLite (시험에서만 쓴다). */
class JdbcDb(file: File) : Db {
    private val conn = DriverManager.getConnection("jdbc:sqlite:${file.path}")

    override fun query(sql: String, args: List<Any?>): List<List<Any?>> = conn.prepareStatement(sql).use { st ->
        args.forEachIndexed { i, a -> st.setObject(i + 1, a) }
        if (!st.execute()) return emptyList()
        st.resultSet.use { r ->
            val n = r.metaData.columnCount
            val out = mutableListOf<List<Any?>>()
            while (r.next()) out += (1..n).map { r.getObject(it) }
            out
        }
    }

    override fun exec(sql: String, args: List<Any?>) {
        conn.prepareStatement(sql).use { st -> args.forEachIndexed { i, a -> st.setObject(i + 1, a) }; st.execute() }
    }

    override fun <T> tx(block: () -> T): T {
        conn.autoCommit = false
        try { return block().also { conn.commit() } } catch (e: Throwable) { conn.rollback(); throw e } finally { conn.autoCommit = true }
    }
}

fun testStore(folder: File) = Store(folder) { JdbcDb(it) }

